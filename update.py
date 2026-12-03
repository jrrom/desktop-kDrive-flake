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


KDRIVE_URL: str = "https://www.infomaniak.com/drive/latest"

# --- Main ---

m = hl.sha256();

r = requests.get(KDRIVE_URL, timeout=10)
r.raise_for_status()

download: dict[str, str] = r.json()["linux-amd64"]
download_link   : str = download["downloadurl"]
download_version: str = download["version"]

data = requests.get(download_link, timeout=120).content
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

console = Console()
console.print(t)

# --- Write to file ---

with open("default.nix", "r+") as default:
    result = default.read()
    _ = default.seek(0)
    _ = default.write(re.sub(r"(# START)(.|\s)+?(# END)", new_text, result))
    _ = default.truncate()

# --- Run Nix commands ---

now = datetime.now(ZoneInfo("UTC"))  # put any timezone name here

for cmd in [
    ["nix", "flake", "update"],
    ["git", "add", "-A"],
    ["git", "commit", "-m", f"UPDATE {now.isoformat()}"],
    ["git", "push", "-u", "origin", "main"],
]:
    console.print(f"[bold blue]>[/] {shlex.join(cmd)}", markup=True, highlight=False)
    _ = subprocess.run(cmd, check=True)
    
# --- End ---

console.print("Completed", style="green")
exit(1)
