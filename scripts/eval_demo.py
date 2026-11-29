#!/usr/bin/env python3
"""30-second offline demo: python scripts/eval_demo.py --run out/<run>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenetruth.eval.cli import main

sys.exit(main(["demo"] + sys.argv[1:]))
