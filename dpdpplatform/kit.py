"""The agent download, zipped from the same files the tests run."""
import io
import zipfile
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@cache
def agent_zip() -> bytes:
    files = {f"dpdpagent/{p.name}": p for p in (ROOT / "dpdpagent").glob("*.py")}
    files |= {"README.md": ROOT / "agentkit/README.md", "pyproject.toml": ROOT / "agentkit/pyproject.toml",
              "config.example.yaml": ROOT / "config.example.yaml",
              "notice.template.yaml": ROOT / "notice.template.yaml"}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted(files):  # fixed dates, so the same code gives the same checksum
            info = zipfile.ZipInfo("dpdp-agent/" + name, (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name].read_bytes(), zipfile.ZIP_DEFLATED)
    return out.getvalue()
