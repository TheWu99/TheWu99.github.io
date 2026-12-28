"""Notify participating search engines about changed public URLs after deployment."""
import json
import os
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from build_site import BASE, KEY, url

site = Path(sys.argv[1])
all_urls = {element.text for element in ET.parse(site / "sitemap.xml").findall(".//{*}loc")}
before = os.environ.get("BEFORE", "")
if before and before != "0" * 40:
    try:
        files = subprocess.check_output(["git", "diff", "--name-only", before, "HEAD"], text=True).splitlines()
        changes = {url(f) for f in files if f.endswith(".html")} & all_urls
        if any(f.startswith("blogs/") for f in files):
            changes.add(BASE + "/blogs/")
        if any(f.startswith("scripts/") or f.startswith(".github/") for f in files):
            changes = all_urls
    except subprocess.CalledProcessError:
        changes = all_urls
else:
    changes = all_urls
if not changes:
    print("No public URLs changed")
    sys.exit(0)
payload = json.dumps({"host": "thewu99.com", "key": KEY, "keyLocation": BASE + "/" + KEY + ".txt",
                      "urlList": sorted(changes)}).encode()
request = urllib.request.Request("https://api.indexnow.org/indexnow", payload, {"Content-Type": "application/json; charset=utf-8"})
for attempt in range(3):
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            print("IndexNow response:", response.status, "URLs:", len(changes))
        break
    except Exception as exc:
        if attempt == 2:
            raise
        print("Retrying IndexNow:", exc)
        time.sleep(15)
