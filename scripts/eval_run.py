#!/usr/bin/env python3
"""scenetruth eval wrapper: python scripts/eval_run.py eval --run out/<run> --models ..."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenetruth.eval.cli import main

sys.exit(main(["eval"] + sys.argv[1:] if sys.argv[1:2] != ["eval"] else sys.argv[1:]))
