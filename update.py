#!/usr/bin/env python

import requests
import hashlib as hl
import re
from rich.table import Table
from rich.console import Console
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
import shlex
import base64
import sys
import os

KDRIVE_URL: str = "https://www.infomaniak.com/drive/latest"

console = Console()

def run(cmd: list[str]) -> None:
    console.print(f"[bold blue]>[/] {shlex.join(cmd)}", markup=True, highlight=False)
    _ = subprocess.run(cmd, check=True)

def publish() -> None:
    run(["git", "add", "-A"])
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        console.print("Nothing to commit", style="green")
        return
    now = datetime.now(ZoneInfo("UTC"))  # put any timezone name here
    run(["nix", "build", "--no-link", "."])
    run(["git", "commit", "-m", f"UPDATE {now.isoformat()}"])
    run(["git", "push", "-u", "origin", "main"])

# --- Main ---

os.chdir(os.path.dirname(os.path.abspath(__file__)))

r = requests.get(KDRIVE_URL, timeout=10)
r.raise_for_status()

download: dict[str, str] = r.json()["linux-amd64"]
download_link   : str = download["downloadurl"]
download_version: str = download["version"]

with open("default.nix") as default:
    current = re.search(r'version = "([^"]+)";', default.read())
if current and current[1] == download_version:
    console.print(f"kDrive {download_version} is up to date", style="green")
    publish()
    sys.exit(0)

d = requests.get(download_link, timeout=120)
d.raise_for_status()
data = d.content
download_hash = "sha256-" + base64.b64encode(hl.sha256(data).digest()).decode()

new_text: str = f"""# START
  version = "{download_version}";

  src = pkgs.fetchurl {{
    url  = "{download_link}";
    hash = "{download_hash}";
  }};
# END"""

# --- Console ---

t = Table()

t.add_column("Flake", style="blue")
t.add_column("Value", style="green")

t.add_row("Link", download_link)
t.add_row("Version", download_version)
t.add_row("Hash", download_hash)

console.print(t)

# --- Write to file ---

with open("default.nix", "r+") as default:
    result = default.read()
    _ = default.seek(0)
    updated, count = re.subn(r"# START.*?# END", new_text, result, flags=re.DOTALL)
    if count != 1:
        sys.exit(f"error: expected one '# START ... # END' block in default.nix, found {count}")
    _ = default.write(updated)
    _ = default.truncate()

# --- Run Nix commands ---

run(["nix", "flake", "update"])
publish()

# --- End ---

console.print("Completed", style="green")
