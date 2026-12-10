import subprocess, sys
for cmd in (["scripts/engine.py","--verify-lean"],["scripts/vanga.py","check"],["data/statute_examples_verify.py"]):
    subprocess.run([sys.executable,*cmd], check=True)
