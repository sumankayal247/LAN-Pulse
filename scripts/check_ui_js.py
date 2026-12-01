"""Extract browser scripts from both shipped and GitHub Pages UIs for syntax checks."""
from pathlib import Path
import re

targets = {
    "src/lan_pulse/static/index.html": "/tmp/lan-pulse-ui.js",
    "docs/index.html": "/tmp/lan-pulse-pages.js",
}
for source, destination in targets.items():
    html = Path(source).read_text(encoding="utf-8")
    match = re.search(r"<script>(.*?)</script>", html, re.DOTALL)
    if match is None:
        raise SystemExit(f"{source} has no script block")
    Path(destination).write_text(match.group(1), encoding="utf-8")
