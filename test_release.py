import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile
import launcher


def payload(value="1.1.0", extra=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name in launcher.FILES:
            archive.writestr(name, value if name == "VERSION" else "test")
        if extra:
            archive.writestr(extra, "bad")
    return out.getvalue()


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.dest = self.home / "app"
        self.dest.mkdir()
        (self.dest / "VERSION").write_text("1.0.0")

    def test_extract_valid(self):
        data = payload()
        launcher.extract(data, hashlib.sha256(data).hexdigest(), self.dest, "1.1.0")
        self.assertEqual(launcher.read_version(self.dest), "1.1.0")

    def test_bad_hash(self):
        with self.assertRaises(ValueError):
            launcher.extract(payload(), "0" * 64, self.dest, "1.1.0")

    def test_traversal_and_wrong_version(self):
        for data in (payload(extra="../escape"), payload("2.0.0")):
            with self.assertRaises(ValueError):
                launcher.extract(data, hashlib.sha256(data).hexdigest(), self.dest, "1.1.0")

    def test_state_roundtrip(self):
        state = {"active": "v1.0.0-safe", "previous": None}
        launcher.save_state(self.home, state)
        self.assertEqual(launcher.load_state(self.home), state)
        launcher.save_state(self.home, {"active": "../escape"})
        with self.assertRaises(ValueError):
            launcher.load_state(self.home)

    def test_release_metadata(self):
        name = f"{launcher.APP}-v1.1.0.zip"
        asset = {"name": name, "browser_download_url":
                 f"https://github.com/{launcher.REPO}/releases/download/v1.1.0/{name}",
                 "digest": "sha256:" + "a" * 64}
        release = {"tag_name": "v1.1.0", "assets": [asset]}
        with patch.object(launcher, "request", return_value=json.dumps(release).encode()):
            self.assertEqual(launcher.latest()[0], "1.1.0")
        asset["digest"] = None
        with patch.object(launcher, "request", return_value=json.dumps(release).encode()):
            with self.assertRaises(ValueError):
                launcher.latest()

    def test_update_failure_and_no_downgrade(self):
        with patch.object(launcher, "latest", side_effect=OSError("offline")):
            self.assertEqual(launcher.update(self.home, self.dest), self.dest)
        with patch.object(launcher, "latest", return_value=("0.9.0", "", "")), patch.object(launcher, "install") as install:
            self.assertEqual(launcher.update(self.home, self.dest), self.dest)
            install.assert_not_called()

    def test_install_failure_preserves_state(self):
        state = {"active": "v1.0.0-safe", "previous": None}
        launcher.save_state(self.home, state)
        with patch.object(launcher.venv.EnvBuilder, "create", side_effect=RuntimeError("failed")):
            with self.assertRaises(RuntimeError):
                launcher.install(self.home, "1.1.0", lambda p: (p / "VERSION").write_text("1.1.0"))
        self.assertEqual(launcher.load_state(self.home), state)
        self.assertEqual(list(self.home.glob("v1.1.0-*")), [])

    def test_install_activates_only_after_tests(self):
        launcher.save_state(self.home, {"active": "v1.0.0-safe", "previous": None})
        with patch.object(launcher.venv.EnvBuilder, "create"), patch.object(launcher.subprocess, "run") as run:
            candidate = launcher.install(self.home, "1.1.0", lambda p: (p / "VERSION").write_text("1.1.0"))
        self.assertEqual(run.call_count, 2)
        self.assertEqual(launcher.load_state(self.home), {"active": candidate.name, "previous": "v1.0.0-safe"})


if __name__ == "__main__":
    unittest.main()
