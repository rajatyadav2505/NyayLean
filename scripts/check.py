#!/usr/bin/env python3
"""Validate the complete source snapshot and replay the Lean-to-browser interfaces."""
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def run(*args):
    subprocess.run(list(args),cwd=ROOT,check=True)

def main():
    run(sys.executable,"scripts/catalogue.py","--verify-lean")
    run(sys.executable,"scripts/engine.py","--verify-lean")
    run(sys.executable,"scripts/combinations.py","--verify-lean")
    run(sys.executable,"scripts/vanga.py","check")
    run(sys.executable,"data/statute_examples_verify.py")
    run(sys.executable,"scripts/broom.py")
    run("lake","env","lean","--run","scripts/check_maxims.lean")
    run(sys.executable,"-m","unittest","discover","-s","tests","-p","test*.py")
    run("node","tests/argument-status.cjs")

if __name__=="__main__":
    main()
