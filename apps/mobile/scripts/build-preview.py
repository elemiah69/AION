"""Assemble l'aperçu navigateur (mode démonstration) en une seule page HTML autonome.

Usage : pnpm export:demo && python3 scripts/build-preview.py dist-demo preview/index.html
"""

import re
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
html = (src / "index.html").read_text()
scripts = re.findall(r'<script src="([^"]+)" defer></script>', html)
bundle = "\n".join((src / s.lstrip("/")).read_text() for s in scripts).replace("</script", "<\\/script")

page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AION mobile, aperçu</title>
<style>
html,body{{height:100%;margin:0}}
body{{overflow:hidden;background:#E4E7EF;display:flex;align-items:center;justify-content:center;font-family:system-ui,sans-serif}}
#root{{display:flex;flex:1;height:100%;max-width:430px;max-height:900px;background:#F6F7FB;overflow:hidden}}
@media (prefers-color-scheme: dark){{body{{background:#05060A}}#root{{background:#0B0D14}}}}
@media (min-width:520px) and (min-height:700px){{#root{{height:calc(100% - 32px);border-radius:28px;box-shadow:0 20px 60px rgba(15,18,34,.25);border:1px solid rgba(15,18,34,.12)}}}}
</style>
<script>
// L'application route sur le chemin de l'URL : on démarre toujours sur « / ».
try {{ if (location.pathname !== "/") history.replaceState(null, "", "/"); }} catch (e) {{}}
</script>
</head>
<body>
<noscript>JavaScript est nécessaire pour cet aperçu.</noscript>
<div id="root"></div>
<script>
{bundle}
</script>
</body>
</html>
"""
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(page)
print(out, f"{len(page) / 1e6:.1f} Mo")
