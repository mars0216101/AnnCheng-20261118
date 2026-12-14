"""Build an offline job board from a reviewed, redacted research file."""
import argparse
import csv
import datetime as dt
import json
from pathlib import Path
from urllib.parse import urlsplit
import re
import unicodedata

UNKNOWN = "待核验"
GROUPS = ("优先研究", "补充确认", "暂不匹配")
COMPANY = "公司全称 产业链环节 展会发现入口 主办方与名单来源 近期动态 产品与客户 创始人与董事长履历 行业身份与上市公司经历 注册资本 实缴 股权结构 融资 高管动向 法律风险与诉讼 关键原文及出处 未列岗位原因".split()
JOB = "岗位名称 城市 岗位类型 招聘类型 职责 学历 专业 经验 语言 必须满足 优先考虑 薪资原文 岗位标识".split()
NOTES = "简历证据 能力缺口 待确认条件 硬条件 分组依据".split()
SRC = "链接 状态 查询日期 原文".split()
META = "行业 研究范围 主要岗位要求 优先方向 待补信息".split()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def val(s):
    check(isinstance(s, str), "字段必须是文本")
    return s.strip()


def fields(record, keys, extra=()):
    check(isinstance(record, dict), "每条记录必须是对象")
    wrong = set(record).difference(keys, extra)
    check(not wrong, "检查多余或拼错的字段 " + ", ".join(sorted(wrong)))
    return {k: val(record.get(k, "")) for k in keys}


def known(s):
    return s not in {"", UNKNOWN, "未知", "待确认", "未披露", "不详", "未体现", "无", "-", "待补充", "无证据", "简历未体现"}


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def unique(seq):
    return list(dict.fromkeys(s for s in seq if s))


def source(row, today):
    s = fields(row, SRC)
    status = s["状态"] or UNKNOWN
    check(status in ("在招", "已关闭", UNKNOWN), "来源状态不正确")
    u = s["链接"]
    if u:
        p = urlsplit(u)
        check(p.scheme in ("https", "http") and p.hostname and not p.username and
              not p.password and not re.search(r"[\s\\\x00-\x1f]", u), "链接须为不含凭据的公开招聘原页")
    when = s["查询日期"]
    if when:
        check(dt.date.fromisoformat(when) <= today, "查询日期不能晚于本轮核验日")
    s["状态"] = status
    return s


def classify(j, today):
    sources = j["来源"]
    states = {s["状态"] for s in sources if s["状态"] != UNKNOWN}
    fresh = any(s["状态"] == "在招" and s["查询日期"] == today.isoformat()
                and s["链接"] and known(s["原文"]) for s in sources)
    status = ("来源冲突" if len(states) > 1 else "已关闭" if states == {"已关闭"}
              else "在招" if fresh else UNKNOWN)
    j["在招状态"] = status
    hard = j["硬条件"]
    check(hard in ("符合", "不符", "待确认"), "硬条件请填符合、不符或待确认")
    pending = []
    if status != "在招":
        pending.append("来源冲突，复核招聘原页" if status == "来源冲突" else "缺本轮在招原页证据")
    if hard != "符合":
        pending.append("硬条件尚待核对")
    for k in ("城市", "岗位类型", "招聘类型", "必须满足", "简历证据", "分组依据"):
        if not known(j[k]):
            pending.append("待补" + k)
    if j["待确认条件"] not in ("", "无", "无待确认条件"):
        pending.append(j["待确认条件"])
    if status == "已关闭" or hard == "不符":
        group = GROUPS[2]
        why = "招聘页已关闭" if status == "已关闭" else "硬条件明确不符"
        if hard == "不符":
            check(known(j["分组依据"]), "请写明哪项硬条件不符")
    elif pending:
        group, why = GROUPS[1], "，".join(pending)
    else:
        group, why = GROUPS[0], "本轮已核实在招，硬条件和经历有对应依据"
    j["建议分组"] = group
    j["理由"] = "。".join(unique([why, j["分组依据"]]))
    for k in JOB + NOTES:
        if not j[k]:
            j[k] = {"薪资原文": "未披露", "待确认条件": "未记录", "能力缺口": "待确认"}.get(k, UNKNOWN)


def prepare(data, today):
    meta = fields(data, META, ("公司", "岗位"))
    check(isinstance(data.get("公司"), list) and data["公司"], "先完成公司调研")
    check(isinstance(data.get("岗位"), list), "岗位应为列表，未发现时填空列表")
    firms = {}
    for r in data["公司"]:
        c = fields(r, COMPANY)
        name = norm(c["公司全称"])
        check(known(name) and name not in firms, "公司名缺失或重复，请先按主体汇总")
        check(c["产业链环节"] in ("上游", "中游", "下游", UNKNOWN, ""), "请核实产业链环节")
        firms[name] = {k: v or UNKNOWN for k, v in c.items()}
    roles = {}
    for r in data["岗位"]:
        raw = fields(r, ["公司全称"] + JOB + NOTES, ("来源",))
        name = norm(raw["公司全称"])
        check(name in firms and known(raw["岗位名称"]), "请核对公司全称和岗位名称")
        raw["公司全称"] = firms[name]["公司全称"]
        raw["硬条件"] = raw["硬条件"] or "待确认"
        check(isinstance(r.get("来源", []), list), "岗位来源应为列表")
        src = [source(s, today) for s in r.get("来源", [])]
        key = (name,) + tuple(norm(raw[k]) for k in JOB)
        if key not in roles:
            roles[key] = dict(raw, 来源=[])
        job = roles[key]
        for k in NOTES:
            if job[k] and raw[k] and job[k] != raw[k]:
                if k == "硬条件":
                    job[k] = "待确认"
                else:
                    job[k] = " ｜ ".join(unique([job[k], raw[k]]))
            elif raw[k]:
                job[k] = raw[k]
        for s in src:
            if s not in job["来源"]:
                job["来源"].append(s)
    for j in roles.values():
        classify(j, today)
    ordered = sorted(roles.values(), key=lambda j: GROUPS.index(j["建议分组"]))
    active = {j["公司全称"] for j in ordered}
    for c in firms.values():
        if c["公司全称"] in active:
            c["未列岗位原因"] = "已列岗位"
        elif c["未列岗位原因"] == UNKNOWN:
            c["未列岗位原因"] = "本次未列出具体岗位，原因待核验"
    return meta, list(firms.values()), ordered


def safe_cell(s):
    if s.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
        return "'" + s
    return s


def table(path, keys, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(keys)
        for r in rows:
            w.writerow([safe_cell(r[k]) for k in keys])


def build(data, today, output):
    meta, companies, jobs = prepare(data, today)
    by = {c["公司全称"]: c for c in companies}
    src_cols = {"链接":"具体JD链接", "状态":"原页状态", "查询日期":"查询日期", "原文":"招聘原文"}
    rows = []
    for j in jobs:
        r = {**by[j["公司全称"]], **j}
        for key, label in src_cols.items():
            r[label] = "\n".join(s[key] or UNKNOWN for s in j["来源"]) or UNKNOWN
        rows.append(r)
    cols = ["公司全称"] + JOB + ["在招状态", "建议分组", "理由"] + NOTES + list(src_cols.values()) + COMPANY[1:]
    summary = ["行业调研摘要", "核验日  " + today.isoformat(),
               f"研究公司 {len(companies)} 家，涉及岗位的公司 {len(set(j['公司全称'] for j in jobs))} 家，去重岗位 {len(jobs)} 条。"]
    for k in ("上游", "中游", "下游", UNKNOWN):
        names = [c["公司全称"] for c in companies if c["产业链环节"] == k]
        summary.append(f"{k}  {len(names)} 家  " + "、".join(names))
    for g in GROUPS:
        summary.append(f"{g}  {sum(j['建议分组']==g for j in jobs)} 条")
    summary.extend(k+"  "+(v or UNKNOWN) for k,v in meta.items())
    gaps = ["待核验清单", "信息缺失不代表没有风险。"]
    for c in companies:
        missing = [k for k in COMPANY[1:-1] if not known(c[k])]
        if c["未列岗位原因"] != "已列岗位":
            missing.append(c["未列岗位原因"])
        if missing:
            gaps.append(c["公司全称"]+"  "+"、".join(missing))
    for j in jobs:
        missing = [k for k in ("学历","专业","语言","经验","薪资原文","能力缺口") if not known(j[k])]
        if j["建议分组"] == GROUPS[1]:
            missing.append(j["理由"])
        if missing:
            gaps.append(" · ".join(j[k] for k in ("公司全称","岗位名称","城市"))+"  "+"、".join(missing))
    if meta["待补信息"]:
        gaps.append(meta["待补信息"])
    payload = {"day": today.isoformat(), "topic": meta["行业"], "companies":companies,"jobs":jobs}
    text = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    template = (Path(__file__).resolve().parents[1]/"assets/board.html").read_text(encoding="utf-8")
    check(template.count("__DATA__")==1, "看板模板异常")
    output.mkdir(parents=True, exist_ok=False)
    table(output/"公司岗位明细表.csv", cols, rows)
    table(output/"公司研究清单.csv", COMPANY, companies)
    for title, lines in (("行业调研摘要",summary), ("待核验清单",gaps)):
        (output/(title+".txt")).write_text("\n\n".join(lines)+"\n",encoding="utf-8")
    (output/"求职看板.html").write_text(template.replace("__DATA__",text), encoding="utf-8")
    print(summary[2])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--as-of", type=dt.date.fromisoformat,default=dt.date.today())
    args = parser.parse_args()
    try:
        build(json.loads(args.input.read_text(encoding="utf-8-sig")), args.as_of, args.output)
    except (OSError, ValueError) as e:
        parser.error(str(e))
