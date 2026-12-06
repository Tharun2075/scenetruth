"""Every validation count a doc states must equal reports/numbers.json (written by `make report` from out/b21-seed42)."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NUMS = ROOT / "reports" / "numbers.json"
DOCS = ["README.md", "TECH.md", "DATASET_CARD.md", "validation/validation.md", "validation/REJECTIONS.md",
        "reports/hmi-audit/summary.md", "docs/INDUSTRY-MAPPING.md", "reports/truth-audit.md", "docs/index.html"]

# (pattern, numbers.json keys for its groups); every match in every doc is checked
PATTERNS = [
    (r"(\d+) agree / (\d+) disagree / (\d+) abstain", ("checker_agree", "checker_disagree", "checker_abstain")),
    (r"checker (\d+) agree / (\d+) disagree", ("checker_agree", "checker_disagree")),
    (r"AGREE (\d+)  DISAGREE (\d+)  ABSTAIN (\d+)", ("hmi_audit_agree", "hmi_audit_disagree", "hmi_audit_abstain")),
    (r"(\d+) candidate scenes thrown away", ("rejected_at_build",)),
    (r"(\d+) of (\d+) candidates", ("rejected_at_build", "candidates")),
    (r"why (\d+) scenes never became tasks", ("rejected_at_build",)),
    (r"rejected_candidates\": (\d+)", ("rejected_at_build",)),
    (r"(\d+) kept of (\d+)", ("tasks_kept", "candidates")),
    (r"(\d+) rejected at build", ("rejected_at_build",)),
    (r"\| TOTAL \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|",
     ("tasks_kept", "rederived_ok", "rejected_at_build", "checker_agree", "checker_disagree", "checker_abstain",
      "wrong_key_rejected", "flat_pixels_rejected")),
    (r"(\d+)/(\d+) answers re-derived", ("rederived_ok", "tasks_kept")),
    (r"checker answers (\d+) of (\d+) tasks", ("checker_agree", "tasks_kept")),
    (r"(\d+) distinct question texts in the final set", ("distinct_questions",)),
    (r"(\d+) distinct images in the final set", ("distinct_images",)),
    (r"(\d+)-(\d+) levels per module", ("levels_min", "levels_max")),
    (r"(\d+) models in the final eval", ("models_final_eval",)),
    (r"`int` \((\d+) tasks\), `choice` \((\d+)\) or `str` \((\d+)\)",
     ("answer_type_int", "answer_type_choice", "answer_type_str")),
]


def _nums():
    if not NUMS.exists():
        pytest.skip("reports/numbers.json not in this tree (Docker image ships code only)")
    return json.loads(NUMS.read_text())


@pytest.mark.parametrize("doc", DOCS)
def test_doc_numbers_match_numbers_json(doc):
    nums = _nums()
    path = ROOT / doc
    if not path.exists():
        pytest.skip(f"{doc} not in this tree")
    text = path.read_text()
    bad = []
    for pat, keys in PATTERNS:
        for m in re.finditer(pat, text):
            got = tuple(int(g) for g in m.groups())
            want = tuple(nums[k] for k in keys)
            if got != want:
                bad.append(f"{m.group(0)!r} says {got}, numbers.json says {want}")
    assert not bad, f"{doc}: " + "; ".join(bad) + ". Fix: edit the doc to the numbers.json value (make report)."


def test_numbers_json_rederives_from_canonical_run():
    nums = _nums()
    if not (ROOT / nums["run"] / "run.json").exists():
        pytest.skip(f"{nums['run']} not built here (make validate builds it)")
    import importlib.util
    spec = importlib.util.spec_from_file_location("report_numbers", ROOT / "scripts" / "report_numbers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.derive(ROOT) == nums, "reports/numbers.json is stale. Fix: make report"


def test_numbers_are_self_consistent():
    nums = _nums()
    assert nums["candidates"] == nums["tasks_kept"] + nums["rejected_at_build"]
    assert nums["checker_agree"] + nums["checker_disagree"] + nums["checker_abstain"] == nums["tasks_kept"]
    assert sum(m["rejected_at_build"] for m in nums["modules"].values()) == nums["rejected_at_build"]
