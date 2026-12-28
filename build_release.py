"""Create the source-distribution ZIP and a SHA256 checksum."""
from pathlib import Path
import hashlib
import zipfile
from launcher import APP, FILES, read_version

root = Path(__file__).resolve().parent
dist = root / "dist"
dist.mkdir(exist_ok=True)
name = f"{APP}-v{read_version(root)}.zip"
asset = dist / name
with zipfile.ZipFile(asset, "w", zipfile.ZIP_DEFLATED) as archive:
    for filename in sorted(FILES):
        archive.write(root / filename, filename)
digest = hashlib.sha256(asset.read_bytes()).hexdigest()
(dist / (name + ".sha256")).write_text(f"{digest}  {name}\n")
print(asset)
