"""SQLite manifest with optimistic versioning, an audit trail, a journal and quarantine.

Rules the tests (T8 a-f) pin down:
  * every row carries ``version``; a write names the version it read and fails with ``StaleWrite``
    when another writer got there first (compare-and-set inside ``BEGIN IMMEDIATE``);
  * ``patch`` without a version re-reads and re-applies until it lands, so concurrent writes to
    different fields both survive, each with its own audit row;
  * a params edit marks the scene's image and answer stale; ``regenerate`` rebuilds image THEN answer;
    only tasks whose scene is fresh and whose status is 'validated' are ever served or exported;
  * claims are unique per (task, model) and evals are UNIQUE(task_id, model);
  * deleting a scene removes exactly its tasks, claims and evals, journaled with the removed ids;
  * tasks.jsonl is an export: its hash is recorded, and a hand edit is detected and quarantined
    (moved aside byte-for-byte), never silently overwritten.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path

from .eval.types import Task

SCHEMA = """
CREATE TABLE IF NOT EXISTS scenes(
  scene_id TEXT PRIMARY KEY, family TEXT NOT NULL, params TEXT NOT NULL, scene TEXT NOT NULL,
  png_sha256 TEXT, image_state TEXT NOT NULL DEFAULT 'fresh', answer_state TEXT NOT NULL DEFAULT 'fresh',
  version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS tasks(
  task_id TEXT PRIMARY KEY, scene_id TEXT NOT NULL REFERENCES scenes(scene_id), family TEXT NOT NULL,
  difficulty INTEGER NOT NULL, image_path TEXT NOT NULL, question TEXT NOT NULL, answer_type TEXT NOT NULL,
  choices TEXT, answer TEXT NOT NULL, meta TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'validated',
  note TEXT, version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS claims(
  task_id TEXT NOT NULL, model TEXT NOT NULL, worker TEXT NOT NULL, ts REAL NOT NULL,
  PRIMARY KEY(task_id, model));
CREATE TABLE IF NOT EXISTS evals(
  eval_id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, model TEXT NOT NULL, raw TEXT,
  correct INTEGER, ts REAL NOT NULL, UNIQUE(task_id, model));
CREATE TABLE IF NOT EXISTS audit(
  audit_id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, entity TEXT NOT NULL, entity_id TEXT NOT NULL,
  field TEXT NOT NULL, old TEXT, new TEXT, version_from INTEGER, version_to INTEGER);
CREATE TABLE IF NOT EXISTS journal(
  journal_id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, op TEXT NOT NULL, entity_id TEXT,
  detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine(
  q_id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, path TEXT NOT NULL, moved_to TEXT NOT NULL,
  sha256 TEXT NOT NULL, content BLOB NOT NULL, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT NOT NULL);
"""

TASK_FIELDS = {"question", "answer_type", "choices", "answer", "meta", "status", "note", "difficulty"}
JSON_FIELDS = {"choices", "answer", "meta"}


class StaleWrite(Exception):
    """The row's version moved on since it was read."""


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._local = threading.local()
        self.conn().executescript(SCHEMA)  # executescript manages its own transaction

    # ---- plumbing ---------------------------------------------------------------------------
    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "c", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=30000")
            self._local.c = c
        return c

    class _Tx:
        def __init__(self, c):
            self.c = c

        def __enter__(self):
            self.c.execute("BEGIN IMMEDIATE")
            return self.c

        def __exit__(self, et, e, tb):
            self.c.execute("COMMIT" if et is None else "ROLLBACK")
            return False

    def tx(self):
        return self._Tx(self.conn())

    def _journal(self, c, op, entity_id, detail):
        c.execute("INSERT INTO journal(ts, op, entity_id, detail) VALUES(?,?,?,?)",
                  (time.time(), op, entity_id, json.dumps(detail, sort_keys=True)))

    # ---- writes from the factory ------------------------------------------------------------
    def upsert_built(self, b, params: dict) -> None:
        t = b.task
        with self.tx() as c:
            c.execute("INSERT INTO scenes(scene_id, family, params, scene, png_sha256) VALUES(?,?,?,?,?) "
                      "ON CONFLICT(scene_id) DO UPDATE SET params=excluded.params, scene=excluded.scene, "
                      "png_sha256=excluded.png_sha256, image_state='fresh', answer_state='fresh', "
                      "version=version+1",
                      (t.task_id, t.family, json.dumps(params, sort_keys=True), json.dumps(b.scene, sort_keys=True),
                       t.meta["png_sha256"]))
            c.execute("INSERT INTO tasks(task_id, scene_id, family, difficulty, image_path, question, answer_type, "
                      "choices, answer, meta) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET "
                      "difficulty=excluded.difficulty, question=excluded.question, answer_type=excluded.answer_type, "
                      "choices=excluded.choices, answer=excluded.answer, meta=excluded.meta, status='validated', "
                      "version=version+1",
                      (t.task_id, t.task_id, t.family, t.difficulty, t.image_path, t.question, t.answer_type,
                       json.dumps(t.choices), json.dumps(t.answer), json.dumps(t.meta, sort_keys=True)))

    # ---- versioned field writes (T8 a, b) ---------------------------------------------------
    def get_task_row(self, task_id: str) -> dict:
        r = self.conn().execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if r is None:
            raise KeyError(task_id)
        d = dict(r)
        for f in JSON_FIELDS:
            d[f] = json.loads(d[f]) if d[f] is not None else None
        return d

    def set_field(self, task_id: str, field: str, value, expected_version: int) -> int:
        """Compare-and-set one field; returns the new version or raises StaleWrite."""
        if field not in TASK_FIELDS:
            raise KeyError(field)
        enc = json.dumps(value, sort_keys=True) if field in JSON_FIELDS else value
        with self.tx() as c:
            row = c.execute(f"SELECT {field} AS v, version FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                raise KeyError(task_id)
            if row["version"] != expected_version:
                raise StaleWrite(f"{task_id}: read v{expected_version}, now v{row['version']}")
            new = expected_version + 1
            c.execute(f"UPDATE tasks SET {field}=?, version=? WHERE task_id=? AND version=?",
                      (enc, new, task_id, expected_version))
            c.execute("INSERT INTO audit(ts, entity, entity_id, field, old, new, version_from, version_to) "
                      "VALUES(?,?,?,?,?,?,?,?)",
                      (time.time(), "task", task_id, field, None if row["v"] is None else str(row["v"]),
                       None if enc is None else str(enc), expected_version, new))
        return new

    def patch(self, task_id: str, field: str, value, retries: int = 20) -> int:
        """Re-read and re-apply until the write lands (the stale-write recovery path)."""
        for _ in range(retries):
            v = self.get_task_row(task_id)["version"]
            try:
                return self.set_field(task_id, field, value, v)
            except StaleWrite:
                continue
        raise StaleWrite(f"{task_id}: gave up after {retries} retries")

    def audit(self, task_id: str) -> list[dict]:
        return [dict(r) for r in self.conn().execute(
            "SELECT * FROM audit WHERE entity_id=? ORDER BY audit_id", (task_id,))]

    # ---- params edit and ordered regeneration (T8 c) ----------------------------------------
    def scene_row(self, scene_id: str) -> dict:
        r = self.conn().execute("SELECT * FROM scenes WHERE scene_id=?", (scene_id,)).fetchone()
        if r is None:
            raise KeyError(scene_id)
        d = dict(r)
        d["params"], d["scene"] = json.loads(d["params"]), json.loads(d["scene"])
        return d

    def edit_params(self, scene_id: str, changes: dict, expected_version: int | None = None) -> int:
        with self.tx() as c:
            r = c.execute("SELECT params, version FROM scenes WHERE scene_id=?", (scene_id,)).fetchone()
            if r is None:
                raise KeyError(scene_id)
            if expected_version is not None and r["version"] != expected_version:
                raise StaleWrite(f"{scene_id}: read v{expected_version}, now v{r['version']}")
            params = {**json.loads(r["params"]), **changes}
            new = r["version"] + 1
            c.execute("UPDATE scenes SET params=?, image_state='stale', answer_state='stale', version=? "
                      "WHERE scene_id=?", (json.dumps(params, sort_keys=True), new, scene_id))
            c.execute("UPDATE tasks SET status='stale', version=version+1 WHERE scene_id=?", (scene_id,))
            c.execute("INSERT INTO audit(ts, entity, entity_id, field, old, new, version_from, version_to) "
                      "VALUES(?,?,?,?,?,?,?,?)", (time.time(), "scene", scene_id, "params", r["params"],
                                                  json.dumps(params, sort_keys=True), r["version"], new))
        return new

    def regenerate_image(self, scene_id: str, run_dir: str | Path):
        """Step 1: rebuild the scene and image from the edited params (answers stay stale)."""
        from .factory import build, write_files

        s = self.scene_row(scene_id)
        p = s["params"]
        b = build(p["family"], p["seed"], p["index"], p["difficulty"])
        write_files(Path(run_dir), b)
        with self.tx() as c:
            c.execute("UPDATE scenes SET scene=?, png_sha256=?, image_state='fresh', version=version+1 "
                      "WHERE scene_id=?", (json.dumps(b.scene, sort_keys=True), b.task.meta["png_sha256"], scene_id))
            self._journal(c, "regenerate_image", scene_id, {"png_sha256": b.task.meta["png_sha256"]})
        return b

    def regenerate_answer(self, scene_id: str, built) -> None:
        """Step 2: refresh the question/answer; refused while the image is still stale."""
        s = self.scene_row(scene_id)
        if s["image_state"] != "fresh" or s["png_sha256"] != built.task.meta["png_sha256"]:
            raise RuntimeError(f"{scene_id}: image must be regenerated before the answer")
        t = built.task
        with self.tx() as c:
            c.execute("UPDATE tasks SET difficulty=?, question=?, answer_type=?, choices=?, answer=?, meta=?, "
                      "status='validated', version=version+1 WHERE scene_id=?",
                      (t.difficulty, t.question, t.answer_type, json.dumps(t.choices), json.dumps(t.answer),
                       json.dumps(t.meta, sort_keys=True), scene_id))
            c.execute("UPDATE scenes SET answer_state='fresh', version=version+1 WHERE scene_id=?", (scene_id,))
            self._journal(c, "regenerate_answer", scene_id, {"answer": t.answer})

    def regenerate(self, scene_id: str, run_dir: str | Path) -> None:
        self.regenerate_answer(scene_id, self.regenerate_image(scene_id, run_dir))

    def served_tasks(self) -> list[dict]:
        """Only validated tasks of fresh scenes; stale rows are never served."""
        rows = self.conn().execute(
            "SELECT t.*, s.scene AS scene_json FROM tasks t JOIN scenes s ON s.scene_id=t.scene_id "
            "WHERE t.status='validated' AND s.image_state='fresh' AND s.answer_state='fresh' "
            "ORDER BY t.task_id").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            task = Task(d["task_id"], d["family"], d["difficulty"], d["image_path"], d["question"], d["answer_type"],
                        json.loads(d["choices"]), json.loads(d["answer"]), json.loads(d["meta"]))
            out.append({"task": task, "scene": json.loads(d["scene_json"]), "version": d["version"]})
        return out

    # ---- claims and evals (T8 d) -------------------------------------------------------------
    def claim(self, task_id: str, model: str, worker: str) -> bool:
        with self.tx() as c:
            cur = c.execute("INSERT OR IGNORE INTO claims(task_id, model, worker, ts) VALUES(?,?,?,?)",
                            (task_id, model, worker, time.time()))
            return cur.rowcount == 1

    def record_eval(self, task_id: str, model: str, worker: str, raw: str, correct: bool) -> bool:
        """Only the claim holder may write, and at most one eval row per (task, model)."""
        with self.tx() as c:
            r = c.execute("SELECT worker FROM claims WHERE task_id=? AND model=?", (task_id, model)).fetchone()
            if r is None or r["worker"] != worker:
                return False
            cur = c.execute("INSERT OR IGNORE INTO evals(task_id, model, raw, correct, ts) VALUES(?,?,?,?,?)",
                            (task_id, model, raw, int(correct), time.time()))
            return cur.rowcount == 1

    def evals(self, task_id: str | None = None) -> list[dict]:
        q, a = ("SELECT * FROM evals WHERE task_id=?", (task_id,)) if task_id else ("SELECT * FROM evals", ())
        return [dict(r) for r in self.conn().execute(q, a)]

    # ---- delete (T8 e) -----------------------------------------------------------------------
    def delete_scene(self, scene_id: str) -> dict:
        with self.tx() as c:
            tids = [r[0] for r in c.execute("SELECT task_id FROM tasks WHERE scene_id=?", (scene_id,))]
            marks = ",".join("?" * len(tids))
            eids = [r[0] for r in c.execute(f"SELECT eval_id FROM evals WHERE task_id IN ({marks})", tids)]
            claims = [list(r) for r in c.execute(f"SELECT task_id, model FROM claims WHERE task_id IN ({marks})",
                                                 tids)]
            c.execute(f"DELETE FROM evals WHERE task_id IN ({marks})", tids)
            c.execute(f"DELETE FROM claims WHERE task_id IN ({marks})", tids)
            c.execute(f"DELETE FROM tasks WHERE task_id IN ({marks})", tids)
            n = c.execute("DELETE FROM scenes WHERE scene_id=?", (scene_id,)).rowcount
            if n != 1:
                raise KeyError(scene_id)
            detail = {"scene_id": scene_id, "task_ids": tids, "eval_ids": eids, "claims": claims}
            self._journal(c, "delete_scene", scene_id, detail)
        return detail

    def journal(self, op: str | None = None) -> list[dict]:
        q = "SELECT * FROM journal" + (" WHERE op=?" if op else "") + " ORDER BY journal_id"
        out = []
        for r in self.conn().execute(q, (op,) if op else ()):
            d = dict(r)
            d["detail"] = json.loads(d["detail"])
            out.append(d)
        return out

    # ---- JSON export guard (T8 f) ------------------------------------------------------------
    def _render_jsonl(self) -> bytes:
        return "".join(r["task"].to_json() + "\n" for r in self.served_tasks()).encode()

    def export_jsonl(self, path: str | Path) -> str:
        """Write tasks.jsonl, but never over a file that was edited by hand since the last export."""
        p = Path(path)
        if p.exists() and self.check_export(p) == "edited":
            self.quarantine_file(p, "hand edit detected before export")
        data = self._render_jsonl()
        p.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        with self.tx() as c:
            c.execute("INSERT INTO kv(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                      (f"export:{p.name}", digest))
        return digest

    def check_export(self, path: str | Path) -> str:
        p = Path(path)
        r = self.conn().execute("SELECT v FROM kv WHERE k=?", (f"export:{p.name}",)).fetchone()
        if not p.exists():
            return "missing"
        if r is None:
            return "unknown"
        return "ok" if hashlib.sha256(p.read_bytes()).hexdigest() == r["v"] else "edited"

    def quarantine_file(self, path: str | Path, reason: str) -> Path:
        p = Path(path)
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        qdir = p.parent / "quarantine"
        qdir.mkdir(exist_ok=True)
        dest = qdir / f"{p.name}.{digest[:12]}"
        p.replace(dest)
        with self.tx() as c:
            c.execute("INSERT INTO quarantine(ts, path, moved_to, sha256, content, reason) VALUES(?,?,?,?,?,?)",
                      (time.time(), str(p), str(dest), digest, data, reason))
            self._journal(c, "quarantine", p.name, {"moved_to": str(dest), "sha256": digest, "reason": reason})
        return dest

    def quarantined(self) -> list[dict]:
        return [dict(r) for r in self.conn().execute("SELECT * FROM quarantine ORDER BY q_id")]
