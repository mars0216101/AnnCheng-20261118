"""Inspect the four registered siblings locally. Never import their code."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def inspect_member(folder, name, expected):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("未安装或目录异常")
    for relative, digest in expected.items():
        parts = relative.split("/")
        if any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts):
            raise ValueError("名册路径异常")
        item = folder
        for part in parts:
            item = item / part
            if item.is_symlink():
                raise ValueError("成员路径异常")
        if not item.is_file() or hashlib.sha256(item.read_bytes()).hexdigest() != digest:
            raise ValueError("文件缺失、被定制或与本版不一致，请核对 " + relative)
    if "SKILL.md" not in expected:
        raise ValueError("缺少入口登记")
    front = (folder / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
    if not re.search(r"^name: " + re.escape(name) + r"$", front, re.M):
        raise ValueError("名称与目录不符")
    handoff = re.findall(r"^    (接手|交付|不做)　(.+)$", front, re.M)
    if [k for k, _ in handoff] != ["接手", "交付", "不做"]:
        raise ValueError("接手说明缺失")
    return dict(handoff)


def discover(root=ROOT):
    roster = json.loads((root / "references/registry.json").read_text(encoding="utf-8"))
    result = {"总入口": "anncheng", "可用": {}, "需核对": {}}
    for name, expected in roster.items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name) or name == "anncheng":
            raise ValueError("名册名称异常")
        try:
            handoff = inspect_member(root.parent / name, name, expected)
            result["可用"][name] = {"位置": f"../{name}/SKILL.md", **handoff}
        except (OSError, ValueError, IndexError) as e:
            result["需核对"][name] = str(e)
    result.update(收录总数=1+len(roster), 可用总数=1+len(result["可用"]))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", action="store_true")
    args = parser.parse_args()
    try:
        report = discover()
        if args.count:
            print(f'共收录 {report["收录总数"]} 个，当前可用 {report["可用总数"]} 个，含 1 个总入口。')
        else:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        if report["需核对"]:
            parser.exit(1, "请核对 " + "、".join(report["需核对"]) + "。其他通过检查的工具可以继续使用。\n")
    except (OSError, ValueError, TypeError, AttributeError) as e:
        parser.error("无法读取本版名册，请核对完整包。"+str(e))
