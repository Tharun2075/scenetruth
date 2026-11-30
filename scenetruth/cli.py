"""`scenetruth` command line: make, verify, report, and (from the eval package) eval/demo."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Optional

import typer

from .core import MAX_DIFFICULTY, resolve_families

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Verifiable visual reasoning tasks.")
report_app = typer.Typer(no_args_is_help=True, help="Run reports.")
app.add_typer(report_app, name="report")


def _run_dir(out: str, run: Optional[str], seed: int) -> Path:
    return Path(out) / (run or f"seed{seed}")


@app.command()
def make(seed: int = typer.Option(42, help="master seed"),
         n: int = typer.Option(80, help="number of tasks"),
         families: str = typer.Option("hmi", help="legacy | hmi | all | comma-separated family names"),
         difficulty: Optional[int] = typer.Option(None, min=1, max=MAX_DIFFICULTY,
                                                  help="fix difficulty (default: cycle the levels up to --upto)"),
         upto: int = typer.Option(10, min=1, max=MAX_DIFFICULTY,
                                  help="top level of the cycle: 10 = v1 dial, 14 adds the hard levels 11..14"),
         out: str = typer.Option("out", help="output root"),
         run: Optional[str] = typer.Option(None, help="run name (default seed<seed>)")):
    """Generate tasks into out/<run>/ (images/, tasks.jsonl, manifest.sqlite)."""
    from .factory import make_run

    try:
        fams = resolve_families(families)
    except ValueError as e:
        raise typer.BadParameter(str(e))
    d = _run_dir(out, run, seed)
    s = make_run(d, seed, n, fams, difficulty, log=typer.echo, upto=upto)
    typer.echo(f"wrote {s['tasks']} tasks to {d} ({s['rejected_candidates']} candidate scenes rejected by the gate)")


@app.command()
def verify(run: str = typer.Argument(..., help="run directory")):
    """Re-check every served task from disk: hashes, pixel re-derivation, scorer on the true answer."""
    from .factory import verify_run

    r = verify_run(run)
    for tid, problems in r["bad"][:20]:
        typer.echo(f"FAIL {tid}: {', '.join(problems)}")
    typer.echo(f"verified {r['ok']} ok, {len(r['bad'])} bad; tasks.jsonl {r['tasks_jsonl']}")
    if r["bad"] or r["tasks_jsonl"] != "ok":
        raise typer.Exit(1)


@app.command()
def validate(run: str = typer.Option(..., "--run", help="run directory"),
             out: str = typer.Option("validation", "--out", help="where validation.md/.csv go")):
    """Re-derive every task from pixels, run the independent checker and mutation tests, write validation.md."""
    from .validate import validate_run

    r = validate_run(run, out)
    typer.echo(f"validated {r['ok']}/{r['tasks']} re-derived, checker disagreements {r['disagree']}, "
               f"tasks.jsonl {r['tasks_jsonl']} -> {out}/validation.md")
    if r["bad"] or r["disagree"] or r["tasks_jsonl"] != "ok":
        raise typer.Exit(1)


@report_app.command("variation")
def report_variation(run: str = typer.Argument(..., help="run directory")):
    """Coverage, duplicate rate and perceptual spread, plus a plot."""
    from .reports import variation

    r = variation(run)
    typer.echo(json.dumps({k: v for k, v in r.items() if k not in ("templates", "phash_by_family")}, indent=1))


@report_app.command("repeatability")
def report_repeatability(run: str = typer.Argument(..., help="run directory")):
    """Rebuild every task from its seed and compare PNG bytes and answers."""
    from .reports import repeatability

    r = repeatability(run)
    typer.echo(f"{r['identical']}/{r['tasks']} identical")
    if r["different"]:
        raise typer.Exit(1)


def _hook_eval() -> None:
    try:
        from .eval import cli as ecli
    except Exception:  # eval package optional
        return
    if hasattr(ecli, "register"):
        ecli.register(app)
        return
    ctx = {"allow_extra_args": True, "ignore_unknown_options": True, "help_option_names": []}

    for name in ("eval", "demo"):
        def _cmd(c: typer.Context, _name: str = name):
            raise typer.Exit(ecli.main([_name, *c.args]) or 0)
        app.command(name, context_settings=ctx, help=f"model evaluation ({name}); see `{name} --help`")(_cmd)


_hook_eval()


def main(argv: Optional[List[str]] = None) -> None:
    app(args=argv if argv is not None else sys.argv[1:], prog_name="scenetruth")


if __name__ == "__main__":
    main()
