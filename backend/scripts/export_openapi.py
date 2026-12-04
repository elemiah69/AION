"""Écrit le schéma OpenAPI de l'API (source du client TypeScript partagé).

Usage : uv run python scripts/export_openapi.py ../packages/api-client/openapi.json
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
