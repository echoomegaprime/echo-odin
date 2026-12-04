"""Build deterministic connector packages and hashes without third-party dependencies."""
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
OUT = HERE / "downloads"
VERSION = "0.3.0"


def archive(folder, target, names):
    with ZipFile(OUT / target, "w") as bundle:
        for name in sorted(names):
            item = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            item.external_attr = 0o100644 << 16
            # Stable bytes on Windows and Linux regardless of git checkout line endings.
            data = (HERE / folder / name).read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
            bundle.writestr(item, data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    desktop = f"odinthor-{VERSION}.mcpb"
    portable = f"odinthor-agent-plugin-{VERSION}.zip"
    archive("desktop", desktop, ["manifest.json", "server/index.js"])
    archive("portable", portable, ["plugin.json", "mcp.json"])
    names = [desktop, portable, "claude-code.mcp.json", "gemini.settings.json"]
    sums = []
    for name in sorted(names):
        path = OUT / name
        if name.endswith(".json"):
            path.write_bytes(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8"))
        sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {name}\n")
    (OUT / "SHA256SUMS.txt").write_bytes("".join(sums).encode())
