#!/usr/bin/env python3
"""Build a source index or retrieve named exhibits. This never infers recruitment."""
import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
LABELS = {
    "name": "公司名称 企业名称 参展商名称 参展企业 展商名称 展商 企业 公司 company companyname exhibitor",
    "venue": "展馆 场馆 馆名 hall venue",
    "booth": "展厅/展位号 展位号 展位 展台号 booth",
    "industry": "行业分类 行业 大类 sector industry",
    "segment": "细分领域 细分赛道 细分方向 赛道 segment",
    "business": "主营业务信息 主营业务 业务描述 核心产品 公司简介 企业简介 产品介绍 产品 business product",
    "en": "英文名 英文名称 公司英文名 企业英文名 englishname",
}
def norm(v):
    return ' '.join(unicodedata.normalize('NFKC',str(v)).casefold().split())

HEAD = {norm(h): key for key,names in LABELS.items() for h in names.split()}
def locate(rows):
    for n,row in enumerate(rows[:40]):
        mapping = {}
        for i,c in enumerate(row):
            key=HEAD.get(norm(c).replace(' ', ''))
            if key:
                mapping.setdefault(key,i)
        if 'name' in mapping:
            return n,mapping
    raise ValueError('前 40 行未识别到公司名称列。请指定正确表或整理为含公司名称列的 CSV。')

def load_table(path, sheet):
    if path.suffix.lower() in ('.tsv','.csv'):
        if sheet:
            raise ValueError('CSV/TSV 不用指定工作表。')
        with path.open(encoding='utf-8-sig',newline='') as f:
            return path.name,list(csv.reader(f,delimiter='\t' if path.suffix.lower()=='.tsv' else ','))
    if path.suffix.lower()!='.xlsx':
        raise ValueError('只读 xlsx、UTF-8 CSV/TSV，其他资料请先转录。')
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise ValueError('读取 xlsx 需要 openpyxl，请改用带此库的 Python，或传入 UTF-8 CSV/TSV。')
    book=load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        if not sheet:
            sheet='全部汇总' if '全部汇总' in book.sheetnames else (book.sheetnames[0] if len(book.sheetnames)==1 else None)
        if sheet not in book.sheetnames:
            raise ValueError('请用 --sheet 选择唯一底表，可选 '+', '.join(book.sheetnames))
        return sheet,list(book[sheet].values)
    finally:
        book.close()

def make_index(path,sheet):
    name,rows=load_table(path,sheet)
    header,cols=locate(rows)
    grouped,unresolved={},[]
    hints=defaultdict(set)
    by_id={}
    count=0
    for line,row in enumerate(rows[header+1:],header+2):
        if not any(x is not None and str(x).strip() for x in row):
            continue
        count+=1
        item={k:str(row[i]).strip() for k,i in cols.items() if i<len(row) and row[i] is not None and str(row[i]).strip()}
        raw=item.get('name','')
        if norm(raw) in ('','-','—','/','unknown','未知','不详','待核验','n/a','未披露','待确认') or norm(raw) in HEAD or re.fullmatch(r'(总计|合计|小计)([：:\s0-9家]*)',raw):
            unresolved.append(line)
            continue
        item['row']=line
        key=(norm(raw),norm(item.get('en','')))
        if key not in grouped:
            uid='C'+hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()[:12]
            if uid in by_id:
                raise ValueError('编号冲突，须人工复核。')
            by_id[uid]=key
            grouped[key]={'id':uid,'name':raw,'sources':[]}
        company=grouped[key]
        company['sources'].append(item)
        for alt in [*re.split(r'\s+[/／]\s+',raw),item.get('en','')]:
            if len(norm(alt))>=2:
                hints[norm(alt)].add(company['id'])
    if not grouped:
        raise ValueError('未找到可识别公司。请核对表头、工作表和公式缓存。')
    companies=list(grouped.values())
    size=Counter(len(x['sources']) for x in companies)
    groups={k:sorted(v) for k,v in hints.items() if len(v)>1}
    return {'source':path.name,'sheet':name,'header_row':header+1,
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'stats':{'nonblank_rows':count,'indexed_rows':count-len(unresolved),'name_groups':len(companies),
                     'multirow_groups':len(companies)-size[1],'unresolved_rows':unresolved,
                     'alias_candidates':len(groups)},'possible_aliases':groups,'companies':companies}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--waic',action='store_true',help='use the included WAIC 2026 extract')
    src.add_argument('--input',type=Path,help='xlsx / UTF-8 csv / tsv')
    parser.add_argument('--sheet')
    parser.add_argument('--search',help='literal text across indexed fields')
    parser.add_argument('--id',action='append',help='repeat to select several company IDs')
    parser.add_argument('--out',type=Path,help='create a new JSON file without replacing an existing one')
    a=parser.parse_args()
    if a.waic:
        if a.sheet:
            parser.error('内置数据仅使用全部汇总。')
        data=json.loads((PACK/'assets'/'waic-2026.json').read_text(encoding='utf-8'))
    else:
        data=make_index(a.input,a.sheet)
    match=data['companies']
    if a.id:
        unknown=set(a.id)-{c['id'] for c in match}
        if unknown:
            parser.error('编号不在当前底表中 '+', '.join(sorted(unknown)))
        match=[c for c in match if c['id'] in a.id]
    if a.search:
        match=[c for c in match if any(norm(a.search) in norm(val) for r in c['sources'] for k,val in r.items() if k!='row')]
    data['companies']=match
    data['selected']=len(match)
    if a.out:
        with a.out.open('x',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write('\n')
    summary={k:v for k,v in data.items() if k not in ('companies','possible_aliases')}
    if not a.out and (a.id or a.search):
        summary['companies']=match
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,csv.Error) as exc:
        sys.exit(str(exc))
