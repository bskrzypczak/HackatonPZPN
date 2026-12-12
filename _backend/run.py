import os, sys
from pathlib import Path
import client  # client.py z pakietu

for line in Path(__file__).with_name(".env").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

solve = "python solve.py --input {input} --output {output}"
args = ["--url", os.environ["API_URL"], "--key", os.environ["API_KEY"], "--solve", solve]
sys.exit(client.main(args + sys.argv[1:]))