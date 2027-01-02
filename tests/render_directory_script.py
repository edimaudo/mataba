"""Render real inline directory script for Node DOM regression.
From project root: python tests/render_directory_script.py; node tests/test_directory_ui.cjs
Requires the app dependencies and Node.js.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from lxml import html
import main
page=html.fromstring(TestClient(main.app).get("/lawyers").content)
output=Path(".test-output")
output.mkdir(exist_ok=True)
for script in page.xpath("//script[not(@src)]"):
    if "async function load(more=false)" in (script.text or ""):
        (output/"directory.js").write_text(script.text)
        break
else:
    raise RuntimeError("Could not locate directory script")
