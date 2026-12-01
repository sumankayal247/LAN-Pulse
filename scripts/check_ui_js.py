"""Extract the embedded browser script so CI can run Node's syntax checker."""
from pathlib import Path
import re

html = Path("src/lan_pulse/static/index.html").read_text(encoding="utf-8")
match = re.search(r"<script>(.*?)</script>", html, re.DOTALL)
if match is None:
    raise SystemExit("The browser UI has no script block")
Path("/tmp/lan-pulse-ui.js").write_text(match.group(1), encoding="utf-8")
