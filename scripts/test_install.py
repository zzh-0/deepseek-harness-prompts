"""Offline CLI regressions. Run with python3 -B scripts/test_install.py."""

from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


PREFIX = "~/.dsh/playbooks/"
GUIDES = "engineering delivery research experience team continuity".split()


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "用户 目录"
        self.default = self.home / ".dsh"
        self.script = self.root / "scripts/install.py"
        self.script.parent.mkdir()
        shutil.copyfile(Path(__file__).with_name("install.py"), self.script)
        self.source = self.root / "prompts/global.md"
        guides = self.source.parent / "playbooks"
        guides.mkdir(parents=True)
        for name in GUIDES:
            (guides / f"{name}.md").write_text(name)
        self.template = "".join(f"- `{PREFIX}{name}.md`\n" for name in GUIDES)
        self.source.write_text(self.template)

    def cli(self, *args, target="", code=0):
        result = subprocess.run(
            [sys.executable, "-B", self.script, *args], cwd=self.root,
            env={"HOME": str(self.home), "DSH_HOME": str(target)}, capture_output=True,
        )
        self.assertEqual(result.returncode, code, result.stderr)

    def test_default_and_custom(self):
        custom = self.root / "工作 环境"
        for target, path in [(custom, custom), ("", self.default)]:
            self.cli("--check", target=target, code=1)
            self.assertFalse(path.exists())
            self.cli(target=target)
            self.cli("--check", target=target)
            main = path / "AGENTS.md"
            expected = self.template.replace(PREFIX, str(path / "playbooks") + "/")
            self.assertEqual(main.read_text(), expected)
            self.assertEqual(stat.S_IMODE(main.stat().st_mode), 0o600)
            for name in GUIDES:
                self.assertEqual((path / "playbooks" / f"{name}.md").read_text(), name)

    def test_update(self):
        shared = f"`{PREFIX}`\n" + self.template.replace(PREFIX, "")
        self.source.write_text(shared)
        self.cli()
        main = self.default / "AGENTS.md"
        old = main.read_bytes()
        self.assertEqual(old, shared.replace(PREFIX, str(self.default / "playbooks") + "/").encode())
        self.source.write_text(self.template)
        self.cli("--check", code=1)
        self.assertEqual(main.read_bytes(), old)
        self.assertFalse((self.default / "backups").exists())
        self.cli()
        self.cli("--check")
        self.cli()
        backups = list(self.default.glob("backups/*/AGENTS.md"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), old)

    def test_invalid_routes(self):
        for bad in (self.template.split("\n", 1)[1], self.template.replace(PREFIX, "~/wrong/", 1),
                    self.template.replace("engineering", "delivery"), self.template + f"`{PREFIX}`"):
            self.source.write_text(bad)
            self.cli(code=2)
            self.assertFalse(self.default.exists())

    def test_unsafe_paths(self):
        for char in ("\n", "\r", "`"):
            target = self.root / f"x{char}y"
            self.cli(target=target, code=2)
            self.assertFalse(target.exists())
        self.default.mkdir(parents=True)
        (self.default / "AGENTS.md").symlink_to(self.source)
        self.cli(code=2)
        self.assertEqual(self.source.read_text(), self.template)
        self.assertTrue((self.default / "AGENTS.md").is_symlink())


if __name__ == "__main__":
    unittest.main()
