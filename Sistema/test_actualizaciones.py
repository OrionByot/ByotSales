import hashlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path

import actualizaciones as updater


class Response(io.BytesIO):
    status = 200


def fixture(version="2.12.0", content=b"not an executable"):
    tag = "v" + version
    manifest = json.dumps({"version": version, "platform": "windows-x64",
                           "status": "signed", "source_commit": "a"*40,
                           "artifacts": {updater.INSTALLER_NAME: {
                               "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}}}).encode()
    assets = [{"name": name, "size": len(data), "state": "uploaded",
               "browser_download_url": f"https://github.com/{updater.REPO}/releases/download/{tag}/{name}"}
              for name, data in ((updater.MANIFEST_NAME, manifest), (updater.INSTALLER_NAME, content))]
    raw = {"tag_name": tag, "draft": False, "prerelease": False, "body": "Changes",
           "html_url": f"https://github.com/{updater.REPO}/releases/tag/{tag}", "assets": assets}
    return raw, {asset["browser_download_url"]: data for asset, data in zip(assets, [manifest, content])}


class UpdaterTests(unittest.TestCase):
    def test_ignored_release_persists_and_manual_bypasses(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preferences.json'
            r=updater.parse_release(fixture()[0],(2,10,1))
            newer=updater.parse_release(fixture("2.13.0")[0],(2,10,1))
            self.assertTrue(updater.should_offer_notice(r,path=path))
            updater.save_ignored_release(r.tag,path)
            self.assertFalse(updater.should_offer_notice(r,path=path))
            self.assertTrue(updater.should_offer_notice(r,manual=True,path=path))
            self.assertTrue(updater.should_offer_notice(newer,path=path))
            updater.save_ignored_release('',path)
            self.assertTrue(updater.should_offer_notice(r,path=path))

    def test_version_order(self):
        self.assertGreater(updater.version_tuple("v2.11.0"), updater.version_tuple("2.9.9"))
        with self.assertRaises(updater.UpdateError):
            updater.version_tuple("2.11.0-rc.1")

    def test_flagged_release_denied_even_if_marked_stable(self):
        raw, _ = fixture("2.10.1")
        self.assertIsNone(updater.parse_release(raw, (1, 0, 0)))

    def test_draft_pre_and_old(self):
        raw, _ = fixture()
        for key in ("draft", "prerelease"):
            self.assertIsNone(updater.parse_release({**raw, key: True}, (2, 10, 1)))
        self.assertIsNone(updater.parse_release(raw, (2, 12, 0)))

    def test_metadata_only_and_no_pins(self):
        raw, data = fixture()
        calls = []
        def transport(url, **kw):
            calls.append(url)
            return Response(json.dumps(raw).encode())
        release = updater.check_release((2, 10, 1), transport)
        self.assertEqual(calls, [updater.API])
        self.assertFalse(updater.installation_enabled())
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(updater.UpdateError):
                updater.prepare(release, Path(folder), confirmed=True, transport=transport)
        self.assertEqual(calls, [updater.API])

    def test_confirmation_required(self):
        raw, _ = fixture()
        release = updater.parse_release(raw, (2, 10, 1))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(updater.UpdateError):
                updater.prepare(release, Path(folder), enabled=lambda: True,
                                transport=lambda *a, **k: self.fail("unexpected request"))

    def test_malicious_url_and_size(self):
        raw, _ = fixture()
        raw["assets"][0]["browser_download_url"] = "https://example.com/manifest.json"
        raw["assets"][1]["size"] = updater.MAX_INSTALLER + 1
        release = updater.parse_release(raw, (2, 10, 1))
        self.assertIsNone(release.manifest)
        self.assertIsNone(release.installer)

    def test_offline(self):
        def transport(url):
            raise OSError("offline")
        with self.assertRaises(updater.UpdateError):
            updater.check_release((2, 10, 1), transport)

    def test_valid_fake_bytes_verified(self):
        raw, data = fixture()
        signer_calls = []
        release = updater.parse_release(raw, (2, 10, 1))
        with tempfile.TemporaryDirectory() as folder:
            path, digest = updater.prepare(release, Path(folder), confirmed=True,
                                           enabled=lambda: True, transport=lambda url, **k: Response(data[url]),
                                           signer=lambda path, version: signer_calls.append(path))
            self.assertEqual(path.read_bytes(), b"not an executable")
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(signer_calls, [path])

    def test_wrong_digest_rejected_and_cleanup(self):
        raw, data = fixture()
        release = updater.parse_release(raw, (2, 10, 1))
        data[release.installer.url] = b"X"*release.installer.size
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(updater.UpdateError, "SHA-256"):
                updater.prepare(release, Path(folder), confirmed=True, enabled=lambda: True,
                                transport=lambda url, **k: Response(data[url]),
                                signer=lambda path, version: self.fail("must not reach signature"))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_unsigned_manifest(self):
        raw, data = fixture()
        release = updater.parse_release(raw, (2, 10, 1))
        doc = json.loads(data[release.manifest.url])
        doc["status"] = "unsigned"
        with self.assertRaises(updater.UpdateError):
            updater.verify_manifest(json.dumps(doc).encode(), release)

    def test_pinned_signature_required(self):
        def runner(*a, **kw):
            return types.SimpleNamespace(returncode=0, stdout="b"*64 + "|ByotSales|2.11.0.0")
        with self.assertRaises(updater.UpdateError):
            updater.verify_signature(Path("fake.exe"), (2, 11, 0), pins={"a"*64}, runner=runner)
        updater.verify_signature(Path("fake.exe"), (2, 11, 0), pins={"b"*64}, runner=runner)

    def test_invalid_signature_even_if_pinned(self):
        def runner(*a, **kw):
            return types.SimpleNamespace(returncode=1, stdout="a"*64 + "|ByotSales|2.11.0.0")
        with self.assertRaises(updater.UpdateError):
            updater.verify_signature(Path("fake.exe"), (2, 11, 0), pins={"a"*64}, runner=runner)

    def test_replayed_signed_version_rejected(self):
        def runner(*a, **kw):
            return types.SimpleNamespace(returncode=0, stdout="a"*64 + "|ByotSales|2.10.1.0")
        with self.assertRaisesRegex(updater.UpdateError, "versión firmada"):
            updater.verify_signature(Path("fake.exe"), (2, 11, 0), pins={"a"*64}, runner=runner)

    def test_wrong_signed_product_rejected(self):
        def runner(*a, **kw):
            return types.SimpleNamespace(returncode=0, stdout="a"*64 + "|OtroProducto|2.11.0.0")
        with self.assertRaises(updater.UpdateError):
            updater.verify_signature(Path("fake.exe"), (2, 11, 0), pins={"a"*64}, runner=runner)

    def test_menu_install_idempotent_and_async(self):
        class Root:
            def __init__(self): self.jobs = {}; self.counter = 0
            def after(self, millis, function):
                self.counter += 1
                self.jobs[self.counter] = (millis, function)
                return self.counter
            def after_cancel(self, job): self.jobs.pop(job, None)
        class Menu:
            def __init__(self): self.commands = []
            def add_command(self, **kw): self.commands.append(kw)
        owner = types.SimpleNamespace(root=Root())
        menu = Menu()
        instance = updater.install(owner, menu)
        self.assertEqual(len(owner.root.jobs), 1)
        self.assertEqual(menu.commands[0]["label"], "Buscar actualizaciones…")
        other_menu = Menu()
        self.assertIs(updater.install(owner, other_menu), instance)
        self.assertEqual(len(owner.root.jobs), 1)
        instance.started = True
        updater.install(owner, Menu())
        self.assertEqual(len(owner.root.jobs), 0)
        instance.busy=True
        instance.schedule_poll()
        self.assertEqual(len(owner.root.jobs), 1)
        instance.schedule_poll()
        self.assertEqual(len(owner.root.jobs), 1)
        instance.stop()
        self.assertEqual(len(owner.root.jobs), 0)


if __name__ == "__main__":
    unittest.main()
