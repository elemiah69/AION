"""Écrit le schéma OpenAPI de l'API (source du client TypeScript partagé).

Usage : uv run python scripts/export_openapi.py ../packages/api-client/openapi.json

Écrit aussi agent-templates.json à côté (les 12 agents préconfigurés, utilisés par l'aperçu
de démonstration mobile, qui fonctionne sans serveur).
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AION_MASTER_KEY", "export-only")

from app.main import create_app  # noqa: E402

out = Path(sys.argv[1])
out.write_text(json.dumps(create_app().openapi(), ensure_ascii=False, indent=2) + "\n")
print(f"{out} ({len(create_app().openapi()['paths'])} routes)")

from dataclasses import asdict  # noqa: E402

from app.modules.agents.templates import TEMPLATES  # noqa: E402

templates_out = out.parent / "agent-templates.json"
templates_out.write_text(
    json.dumps([asdict(t) for t in TEMPLATES], ensure_ascii=False, indent=2) + "\n"
)
