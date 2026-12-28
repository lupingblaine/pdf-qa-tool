"""Install, update and run a versioned Streamlit tool from GitHub Releases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import venv
import zipfile

REPO = "lupingblaine/pdf-qa-tool"
APP = REPO.split("/")[1]
FILES = {"VERSION", "main.py", "utils.py", "requirements.txt", "launcher.py", "test_app.py"}
MAX_BYTES = 20 * 1024 * 1024


def version(value):
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value):
        raise ValueError("Invalid release version")
    return tuple(map(int, value.split(".")))


def read_version(path):
    value = (path / "VERSION").read_text().strip()
    version(value)
    return value


def python_at(path):
    return path / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def request(url, limit=MAX_BYTES):
    req = urllib.request.Request(url, headers={"User-Agent": APP, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Release exceeds size limit")
    return data


def latest():
    release = json.loads(request(f"https://api.github.com/repos/{REPO}/releases/latest"))
    tag = release["tag_name"]
    if not tag.startswith("v") or release.get("draft") or release.get("prerelease"):
        raise ValueError("Not a stable release")
    value = tag[1:]
    version(value)
    name = f"{APP}-v{value}.zip"
    assets = [a for a in release["assets"] if a["name"] == name]
    if len(assets) != 1:
        raise ValueError("Missing release asset")
    asset = assets[0]
    url = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
    digest = asset.get("digest") or ""
    if asset["browser_download_url"] != url or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Missing trusted release digest or unexpected URL")
    return value, url, digest.removeprefix("sha256:")


def extract(data, digest, target, expected):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Release digest mismatch")
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) != len(FILES) or {e.filename for e in entries} != FILES:
            raise ValueError("Unexpected archive contents")
        if sum(e.file_size for e in entries) > MAX_BYTES:
            raise ValueError("Uncompressed release exceeds size limit")
        for entry in entries:
            kind = (entry.external_attr >> 16) & 0o170000
            if entry.is_dir() or kind not in (0, 0o100000):
                raise ValueError("Non-regular archive entry")
            (target / entry.filename).write_bytes(archive.read(entry))
    if read_version(target) != expected:
        raise ValueError("Version does not match release")


def load_state(home):
    path = home / "state.json"
    if not path.exists():
        return {}
    state = json.loads(path.read_text())
    for key in ("active", "previous"):
        name = state.get(key)
        if name is not None and not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-[a-zA-Z0-9_]+", name):
            raise ValueError("Invalid installed application path")
    return state


def save_state(home, state):
    with tempfile.NamedTemporaryFile(mode="w", dir=home, delete=False) as f:
        json.dump(state, f)
        tmp = f.name
    try:
        os.replace(tmp, home / "state.json")
    finally:
        Path(tmp).unlink(missing_ok=True)


def install(home, value, populate):
    version(value)
    candidate = Path(tempfile.mkdtemp(prefix=f"v{value}-", dir=home))
    try:
        populate(candidate)
        if read_version(candidate) != value:
            raise ValueError("Unexpected application version")
        venv.EnvBuilder(with_pip=True).create(candidate / ".venv")
        python = str(python_at(candidate / ".venv"))
        subprocess.run([python, "-m", "pip", "install", "-r", "requirements.txt"],
                       cwd=candidate, check=True, timeout=900)
        subprocess.run([python, "-m", "unittest", "-v", "test_app"], cwd=candidate,
                       check=True, timeout=300)
        state = load_state(home)
        save_state(home, {"active": candidate.name, "previous": state.get("active")})
        return candidate
    except BaseException:
        shutil.rmtree(candidate, ignore_errors=True)
        raise


def update(home, current):
    try:
        value, url, digest = latest()
        if version(value) <= version(read_version(current)):
            return current
        print(f"Installing {APP} {value}...")
        data = request(url)
        return install(home, value, lambda target: extract(data, digest, target, value))
    except Exception as exc:
        print(f"Update unavailable; keeping {read_version(current)} ({exc})", file=sys.stderr)
        return current


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home() / ".local" / "share" / APP)
    parser.add_argument("--no-update", action="store_true")
    parser.add_argument("--install-only", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    home.mkdir(parents=True, exist_ok=True)
    state = load_state(home)
    if args.rollback:
        previous = state.get("previous")
        if not previous or not (home / previous / "VERSION").is_file():
            parser.error("No previous installation")
        save_state(home, {"active": previous, "previous": state["active"]})
        state = load_state(home)
    if state.get("active"):
        current = home / state["active"]
    else:
        source = Path(__file__).resolve().parent
        value = read_version(source)
        def populate(target):
            for filename in FILES:
                shutil.copyfile(source / filename, target / filename)
        current = install(home, value, populate)
    if not args.no_update and not args.rollback:
        current = update(home, current)
    print(f"{APP} {read_version(current)}: {current}")
    if not args.install_only:
        # Run the installed app, not the bootstrap copy.
        return subprocess.call([str(python_at(current / ".venv")), "-m", "streamlit", "run",
                                "main.py", "--server.address", "127.0.0.1"], cwd=current)
    return 0


if __name__ == "__main__":
    sys.exit(run())
