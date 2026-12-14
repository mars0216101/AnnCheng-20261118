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

# Content IDs of the previously released folders, independent of spelling in SKILL.md.
KNOWN = {'anncheng': ['8854ef20c4e583f602ec83d9401525e2b5a8aefc36567bc49d11fbb26b480004',
              'e54e8cf9e68280b06722d26f682c6975e8f4f3be7488803c894de2761732a509'],
 'anncheng-ai-career-radar': ['dcbf7b8deedf462d09fa48ca73962fae86430f877c37a8e0d5c0fdcea776b558',
                              '17a1c7523aabd6706884af60d765d2696d29b55261551c5944b93f155a23ca58'],
 'anncheng-job-board': ['c9096eef411c1120ab13d97c53ce50fc96893e601dce4dfad7acb9e08e8a6681'],
 'anncheng-one-pager': ['30bdde797bf5fa02bb6a7eb7bfad83bad9df56c87a246dc67133df4ab029a178'],
 'super-anjie': ['1678ef64511c7bd35eb96e6f1767520f41a6c51364998ac6f8162ccd8e6b4d84',
                 '000ebc770ef600aca6bb9f88f5fa8cbeacb9122aaad0d21a406fa27e1516c493']}


def fingerprint(hashes):
    data = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def files(path):
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f'需要普通文件夹，未改动 {path}')
    result = {}
    for item in sorted(path.rglob('*')):
        if item.is_symlink() or not (item.is_dir() or item.is_file()):
            raise ValueError(f'请先核对特殊文件 {item}')
        if item.is_file() and item.name != ".DS_Store":
            result[item.relative_to(path).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result

def install(home, dry_run):
    src = ROOT / 'skills'
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or set(manifest) != set(NAMES):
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
        if old is not None and old != manifest[name] and fingerprint(old) not in KNOWN.get(name, ()):
            different = sorted(k for k in set(old) | set(manifest[name])
                               if old.get(k) != manifest[name].get(k))
            raise ValueError(
                f"{name} 可能改过、文件不完整或属于同名工具。已停止整次更新，原目录仍生效。"
                f"与新版不同的文件包括 {', '.join(different[:6])}。"
                f"请先把 {dest} 另存并对比。把个人偏好保存在自己的求职项目中，"
                "需要保留的定制逻辑确认迁移后再升级。不要直接覆盖或删除。")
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
            shutil.copytree(src/name,stage/name,ignore=shutil.ignore_patterns(".DS_Store"))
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
