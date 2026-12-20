"""Install or verify the global DeepSeek Harness instructions and playbooks."""

import argparse
import os
from pathlib import Path
import stat
import sys
import tempfile


SOURCE = Path(__file__).resolve().parents[1] / "prompts"
GUIDES = ("engineering", "delivery", "research", "experience", "team", "continuity")
PREFIX = "~/.dsh/playbooks/"


def read_file(path: Path) -> bytes | None:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"拒绝读写符号链接或非普通文件 {path}")
    return path.read_bytes()


def directory(path: Path) -> None:
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f"需要普通目录 {path}")


def contents(home: Path) -> dict[Path, bytes]:
    directory(SOURCE / "playbooks")
    main = read_file(SOURCE / "global.md") or b""
    # Older prompts give the directory once, followed by bare filenames.
    shared = f"`{PREFIX}`".encode() in main
    if main.count(PREFIX.encode()) != (1 if shared else len(GUIDES)):
        raise ValueError(f"global.md 需要逐篇引用完整路径或统一指定手册目录 {PREFIX}")
    result = {}
    for name in GUIDES:
        rel = Path("playbooks") / f"{name}.md"
        data = read_file(SOURCE / rel)
        ref = rel.name if shared else PREFIX + rel.name
        if not data or not data.strip() or main.count(f"`{ref}`".encode()) != 1:
            raise ValueError(f"手册内容缺失或入口引用不唯一 {rel}")
        result[rel] = data
    # Give the read tool absolute paths without relying on shell expansion.
    prefix = str(home.resolve() / "playbooks") + "/"
    if any(ch in prefix for ch in "\n\r`"):
        raise ValueError("手册路径包含换行或反引号，无法安全写入提示词")
    result[Path("AGENTS.md")] = main.replace(PREFIX.encode(), prefix.encode())
    return result


def replace(path: Path, data: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只核对已安装内容")
    args = parser.parse_args()
    default = Path.home() / ".dsh"
    configured = os.environ.get("DSH_HOME", "").strip()
    home = Path(configured).expanduser().absolute() if configured else default
    directory(home)
    directory(home / "playbooks")
    expected = contents(home)
    old = {key: read_file(home / key) for key in expected}
    changes = [key for key in expected if old[key] != expected[key]]
    if args.check and changes:
        for key in changes:
            print(f"缺失或不一致 {home / key}", file=sys.stderr)
        return 1
    if changes:
        os.umask(0o077)
        backups = home / "backups"
        directory(backups)
        (home / "playbooks").mkdir(mode=0o700, parents=True, exist_ok=True)
        if any(old[key] is not None for key in changes):
            backups.mkdir(mode=0o700, exist_ok=True)
            backup = Path(tempfile.mkdtemp(dir=backups, prefix="instructions-"))
            print(f"变更前的文件保存在 {backup}")
            for key in changes:
                if old[key] is not None:
                    (backup / key).parent.mkdir(mode=0o700, exist_ok=True)
                    replace(backup / key, old[key])
        for key in changes:
            if read_file(home / key) != old[key]:
                raise ValueError(f"安装期间文件已变化，停止覆盖 {home / key}")
            replace(home / key, expected[key])
        for key, data in expected.items():
            if read_file(home / key) != data:
                raise ValueError(f"安装后校验失败 {home / key}")
    print(f"已核对 {len(expected)} 个文件，更新 {len(changes)} 个。目录 {home}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
