"""Check shipped skill metadata and public tool references."""
from pathlib import Path
import re

import yaml

root = Path(__file__).resolve().parents[1]
path = root / ".agents" / "skills"
for kind in ("tutor", "development", "testing", "release"):
    name = "easysudoku-" + kind
    source = (path / name / "SKILL.md").read_text(encoding="utf-8")
    _, metadata, body = source.split("---", 2)
    fields = yaml.safe_load(metadata)
    assert fields["name"] == name and fields["description"].strip() and body.strip()
    if kind == "tutor":
        tutor = body
readme = (root / "README.md").read_text(encoding="utf-8")
from mcp_server import server
import asyncio

tools = asyncio.run(server.list_tools())
assert len(tools) == 5
for tool in tools:
    assert all(re.search(r"\b" + tool.name + r"\b", text) for text in (tutor, readme))
print("PASS: four skill manifests and five documented MCP tools")
