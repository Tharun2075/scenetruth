#!/usr/bin/env python3
"""Render tiny fixture tasks: python scripts/eval_fixtures.py tests/fixtures/run"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenetruth.eval.fixtures import make_fixture_tasks

make_fixture_tasks(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8)
