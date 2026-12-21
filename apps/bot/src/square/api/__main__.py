import json
import sys
from pathlib import Path
from square.api.app import create_app


def plain(node):
    # Kubb drops limits that sit next to a `oneOf`, so the website would silently stop checking them
    if isinstance(node, list):
        return [plain(item) for item in node]
    if not isinstance(node, dict):
        return node
    node = {key: plain(value) for key, value in node.items()}
    if "oneOf" not in node:
        return node
    union = node.pop("oneOf")
    kinds = [kind for kind in union if kind != {"type": "null"}]
    nullable = len(kinds) < len(union)
    if len(kinds) > 1 or (nullable and ("type" not in kinds[0] or "enum" in kinds[0])):
        return {"anyOf": union, **node}
    return {**kinds[0], **node, **({"type": [kinds[0]["type"], "null"]} if nullable else {})}


if len(sys.argv) != 2:
    raise SystemExit("Usage: python -m square.api <path>")

app = create_app(None, secret="", docs=True)
Path(sys.argv[1]).write_text(json.dumps(plain(app.openapi_schema.to_schema()), indent=2) + "\n")
