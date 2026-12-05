import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from organization import inventory, load_memory, save_memory, scan_organization


class OrganizationTests(unittest.TestCase):
    def test_scan_includes_small_files_and_does_not_write_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            desktop = home / "Desktop"
            desktop.mkdir()
            (desktop / "0201 Project").mkdir()
            (desktop / "a.txt").write_text("x")
            (desktop / ".hidden").touch()
            memory = home / "private" / "memory.json"
            report = scan_organization(home, memory)
            items = report["inventory"][0]
            self.assertEqual(items["observed_count"], 2)
            self.assertEqual(items["numbered_count"], 1)
            self.assertEqual(items["skipped_hidden"], 1)
            self.assertEqual(items["entries"][1]["size_bytes"], 1)
            self.assertEqual(report["inventory"][1]["status"], "not_found")
            self.assertEqual(report["memory"]["status"], "not_created")
            self.assertFalse(memory.exists())

    def test_limit_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a").touch()
            (root / "b").touch()
            self.assertTrue(inventory(root, "test", limit=1)["truncated"])
            try:
                (root / "alias").symlink_to(root / "a")
            except OSError:
                self.skipTest("symlink not available")
            entries = inventory(root, "test")["entries"]
            self.assertEqual(next(x for x in entries if x["name"] == "alias")["kind"], "link")

    def test_memory_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = {"naming_rule": "编号_名称", "categories": [{"code": "0201", "label": "Content"}],
                     "desktop_limit": 8, "decisions": ["Keep project roots"]}
            root = Path(tmp)
            src, dest = root / "rules.json", root / "memory.json"
            src.write_text(json.dumps(rules), encoding="utf-8")
            command = [sys.executable, str(ROOT / "scripts" / "organization.py"), "remember",
                       "--rules", str(src), "--memory", str(dest)]
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertFalse(dest.exists())
            subprocess.run(command + ["--confirm"], check=True, capture_output=True)
            self.assertEqual(load_memory(dest)["rules"], rules)
            with self.assertRaises(ValueError):
                save_memory({"desktop_limit": 0}, dest)
            self.assertEqual(load_memory(dest)["rules"], rules)
            dest.write_text("bad json", encoding="utf-8")
            self.assertEqual(load_memory(dest)["status"], "invalid_or_unreadable")


if __name__ == "__main__":
    unittest.main()
