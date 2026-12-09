#!/usr/bin/env python3
"""检查发布内容、文档引用与 shell 示例；不连接手机。"""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def main():
    skill = (ROOT / "SKILL.md").read_text()
    assert skill.startswith("---\n"), "SKILL.md 缺少 frontmatter"
    assert re.search(r"^name: ai-dev-phones$", skill, re.M), "技能名称不匹配"
    assert re.search(r"^description: .+", skill, re.M), "缺少技能描述"
    for path in ROOT.rglob("*"):
        if any(part in (".git", "__pycache__", ".venv", ".local") for part in path.relative_to(ROOT).parts):
            continue
        if not path.is_file() or path.name == "devices.local.json":
            continue
        if path.suffix == ".py":
            compile(path.read_text(), str(path), "exec")
        if path.suffix != ".md":
            continue
        text = path.read_text()
        assert not re.search(r"/Users/[^/\s]+/", text), f"本机绝对路径：{path}"
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if "://" not in target and not target.startswith("#"):
                assert (path.parent / target.split("#", 1)[0]).exists(), (path, target)
        for block in re.findall(r"```bash\n(.*?)\n```", text, re.S):
            result = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
            assert result.returncode == 0, (path, result.stderr)
    print("发布结构、Python 语法、本地文档链接与 Bash 示例检查通过。")


if __name__ == "__main__":
    main()
