"""Install or update only the five bundled anncheng skills. Python 3.9+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
NAMES = ('super-anjie', 'anncheng-ai-career-radar', 'anncheng-job-board', 'anncheng-one-pager', 'anncheng')

PREVIOUS = {'SKILL.md': 'd04161276360ba5e77033c5b924f1f6aef700ae7829f4be2c427593b66a515f2', 'agents/openai.yaml': '77fb03e7869cd36f5db82bbfba10ae18aaef3e07b1028b892a7c15d27d6acae7', 'references/routes.md': '2240d873ff5168eaf03876e2a63cf647c57b4c49d5c7e45c0bcdc102a7158122'}

UPPER_RELEASE = {'SKILL.md': '2523d721d5584f785dcf058a8b9514b28e22b0d3c048d032827dc618f0d98005', 'agents/openai.yaml': '22d522fe3a766769fa1769f5c79599fc4392607f6eaa9e7da4d2141959243dd0', 'references/routes.md': '2e9f3a97313405cc09f39bb818ab5e3d0adfc58df26e0dcae5148d067be2c16f'}

def files(path):
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f'需要普通文件夹，未改动 {path}')
    result = {}
    for item in sorted(path.rglob('*')):
        if item.is_symlink() or not (item.is_dir() or item.is_file()):
            raise ValueError(f'请先核对特殊文件 {item}')
        if item.is_file():
            result[item.relative_to(path).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result

def install(home, dry_run):
    src = ROOT / 'skills'
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    if set(manifest) != set(NAMES):
        raise ValueError('请下载完整的 anncheng 求职工具箱。')
    target = home / 'skills'
    backups = home / 'anncheng-backups'
    for folder in (home, target, backups):
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise ValueError(f'请核对安装位置 {folder}')
    if src.is_symlink():
        raise ValueError('安装源不能是符号链接。')
    # Use directory entries to keep the spelling even on case-insensitive disks.
    routers = [p for p in target.iterdir() if p.name.casefold() == 'anncheng'] if target.is_dir() else []
    if len(routers) > 1:
        raise ValueError('已有多个大小写不同的入口，已保留原件。请勿手动覆盖。')
    upper = None
    if routers and routers[0].name != 'anncheng':
        upper = routers[0]
        if upper.name != 'AnnCheng' or files(upper) != UPPER_RELEASE:
            raise ValueError(f'已有同名工具或改过的旧入口，已保留原件。请勿手动覆盖 {upper}')
        print('将备份旧版求职入口并升级为 $anncheng。')
    change = {}
    for name in NAMES:
        source, dest = src / name, target / name
        if files(source) != manifest[name] or ('\nname: '+name+'\n') not in (source/'SKILL.md').read_text(encoding='utf-8')[:300]:
            raise ValueError(f'{name} 文件缺失或与校验清单不符。请重新解压完整安装包。')
        if dest.is_symlink():
            raise ValueError(f'现有目录是符号链接，请先核对 {dest}')
        # A verified previous release is moved aside before the new name is installed.
        upgrading = name == 'anncheng' and upper is not None
        old = files(dest) if not upgrading and dest.exists() else None
        if name == 'anncheng' and old is not None and old != manifest[name]:
            if ('references/routes.md' not in old or 'SKILL.md' not in old or
                    'anncheng 程安求职助手' not in (dest/'SKILL.md').read_text(encoding='utf-8')[:500]):
                raise ValueError(f'已有同名工具，已保留原件。请勿手动覆盖 {dest}')
        if old is not None and old != manifest[name]:
            if 'SKILL.md' not in old or ('\nname: '+name+'\n') not in (dest/'SKILL.md').read_text(encoding='utf-8')[:300]:
                raise ValueError(f'已有同名的其他目录，未覆盖 {dest}')
            extra = [k for k in old if k not in manifest[name] and Path(k).name!='.DS_Store' and '__pycache__' not in Path(k).parts]
            if extra:
                raise ValueError(f'{dest} 含额外文件，未覆盖。请先将自己的资料另存到其他目录。')
        if old != manifest[name]:
            change[name] = old
        print(name, '将先备份再更新' if upgrading else '已是本版' if old == manifest[name] else '将新装' if old is None else '将先备份再更新')
    legacy = target / 'anjie'
    retire = False
    if legacy.exists() or legacy.is_symlink():
        if not legacy.is_symlink() and legacy.is_dir() and files(legacy) == PREVIOUS:
            retire = True
            print('将备份并停用上版求职助手。')
        else:
            print('保留本地其他版本的旧入口。')
    if dry_run or not (change or retire):
        return
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.anncheng-stage-',dir=home) as tmp:
        stage = Path(tmp)
        for name in change:
            shutil.copytree(src/name,stage/name)
            if files(stage/name) != manifest[name]:
                raise ValueError(f'复制核验失败 {name}')
        saved = None
        if upper is not None or retire or any(old is not None for old in change.values()):
            backups.mkdir(exist_ok=True)
            saved = Path(tempfile.mkdtemp(dir=backups,prefix='before-'))
            print('旧版备份',saved)
        moved, created = [], []
        try:
            if upper is not None:
                if files(upper) != UPPER_RELEASE:
                    raise ValueError('旧入口刚刚发生变化，停止升级。')
                upper.rename(saved/upper.name)
                moved.append(upper.name)
            for name, old in change.items():
                dest = target/name
                if dest.is_symlink() or (files(dest) if dest.exists() else None) != old:
                    raise ValueError(f'目标刚刚发生变化，已停止 {dest}')
                if old is not None:
                    dest.rename(saved/name)
                    moved.append(name)
                (stage/name).rename(dest)
                created.append(name)
            if retire:
                if files(legacy) != PREVIOUS:
                    raise ValueError('旧入口刚刚发生变化，停止升级。')
                legacy.rename(saved/legacy.name)
                moved.append(legacy.name)
            for name in NAMES:
                if files(target/name) != manifest[name]:
                    raise ValueError(f'安装后核验失败 {name}')
        except BaseException:
            for name in reversed(created):
                (target/name).rename(stage/name)
            for name in reversed(moved):
                (saved/name).rename(target/name)
            raise
    print('五个工具均已核对。打开 Codex 新对话，输入 $anncheng 和你的问题。')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='只核对，不写入')
    args=parser.parse_args()
    try:
        install(Path(os.environ.get('CODEX_HOME') or '~/.codex').expanduser().absolute(),args.check)
    except (ValueError,OSError) as exc:
        parser.exit(1, str(exc)+'\n')
