"""Run from a trusted repository copy with python3 -B tools/check_release.py. Local only."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
INDEX = "anncheng"
BUNDLE = "AnnCheng-Career-Toolkit.zip"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(script, home, *args):
    return subprocess.run(
        [sys.executable, "-B", str(script), *args], cwd=home, check=True,
        env=dict(os.environ, HOME=str(home), CODEX_HOME=str(home / "codex")),
        text=True, capture_output=True
    ).stdout


def check_zip(name, expected):
    with zipfile.ZipFile(ROOT / "downloads" / name) as z:
        require(len(z.namelist()) == len(expected) and set(z.namelist()) == set(expected),
                f"{name} 与交付清单不一致")
        for key, digest in expected.items():
            require(sha(z.read(key)) == digest, f"{name} 中的 {key} 已过期")


def main():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    registered = json.loads((SKILLS / INDEX / "references/registry.json").read_text(encoding="utf-8"))
    require(registered == {k:v for k,v in manifest.items() if k != INDEX}, "总入口名册和安装清单不同")
    require(set(manifest) == {p.name for p in SKILLS.iterdir() if p.is_dir()}, "存在未登记或缺失的工具")
    routes = (SKILLS / INDEX / "references/routes.md").read_text(encoding="utf-8")
    require(set(re.findall(r"\.\./([\w-]+)/SKILL\.md", routes)) == set(registered), "路由和名册不同")
    bundle = {n:sha((ROOT/n).read_bytes()) for n in ["README.md","manifest.json","install.py"]}
    for name, hashes in manifest.items():
        folder = SKILLS / name
        require(re.fullmatch(r"[a-z][a-z0-9-]*", name), "入口名须小写")
        actual = {}
        for f in folder.rglob("*"):
            require(not f.is_symlink(), f"发现符号链接 {f}")
            if f.is_file() and f.name != ".DS_Store":
                actual[f.relative_to(folder).as_posix()] = sha(f.read_bytes())
        require(actual == hashes, f"{name} 源文件与清单不符")
        require(f"\nname: {name}\n" in (folder/"SKILL.md").read_text(encoding="utf-8")[:300],
                f"{name} 目录名与声明不同")
        bundle.update({f"skills/{name}/{k}":v for k,v in hashes.items()})
        if name != INDEX:
            archive = "super-anjie-v0.2.zip" if name == "super-anjie" else name+".zip"
            check_zip(archive, {f"{name}/{k}":v for k,v in hashes.items()})
    check_zip(BUNDLE, {"anncheng-career-toolkit/"+k:v for k,v in bundle.items()})
    with tempfile.TemporaryDirectory(prefix="anncheng-check-") as tmp:
        home = Path(tmp)
        run(ROOT/"install.py",home,"--check")
        require(not (home/"codex").exists(), "预检写入了安装目录")
        run(ROOT/"install.py",home)
        run(ROOT/"install.py",home)
        installed = home/"codex/skills"
        require({p.name for p in installed.iterdir()} == set(manifest), "安装结果不完整")
        require(not (home/"codex/anncheng-backups").exists(), "重复安装不应改动原版")
        registry = installed / INDEX / "scripts/list_skills.py"
        status = json.loads(run(registry,home))
        require(set(status["可用"]) == set(registered) and not status["需核对"], "安装后未发现全部子工具")
        # Simulate a customised existing file. Both preview and apply must stop without touching it.
        one = sorted(registered)[0]
        changed = installed / one / "SKILL.md"
        before = changed.read_bytes() + b"\ncustom\n"
        changed.write_bytes(before)
        for args in (["--check"], []):
            try:
                run(ROOT/"install.py", home, *args)
            except subprocess.CalledProcessError as e:
                require(e.returncode == 1 and one in e.stderr and "停止" in e.stderr, "未明确提示定制项")
            else:
                raise ValueError("允许覆盖定制项")
            require(changed.read_bytes()==before, "定制项已被替换")
        try:
            run(registry,home)
        except subprocess.CalledProcessError as e:
            report = json.loads(e.stdout)
            require(set(report["需核对"]) == {one} and set(report["可用"]) == set(registered)-{one},
                    "单个版本不同不应影响其他工具")
        else:
            raise ValueError("版本不符未提示")
    print(f"核验通过。1 个总入口，{len(registered)} 个子工具，完整包与独立包一致。")


if __name__ == "__main__":
    main()
