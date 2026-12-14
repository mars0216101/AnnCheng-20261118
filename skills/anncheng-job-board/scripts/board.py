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
    value = norm(s).strip(" []【】()<>《》,。.:!?_-—")
    return bool(value) and value not in {
        norm(UNKNOWN), "未知", "待确认", "未披露", "不详", "未体现", "无", "待补充", "无证据",
        "简历未体现", "未提供", "待沟通", "待查", "未确定", "暂缺", "未核实", "待定", "待选", "未说明", "未填写", "不确定",
        "待核实", "待补", "填写", "请补充", "未知城市", "暂无", "n/a", "null", "none", "tbd",
    }


def has_action(evidence):
    # Source and action must be present in the same original record. Never test a joined string.
    value = norm(evidence)
    if not known(value) or re.search(
        r"未(?:体现|提供|确认|核实|核验|做过|参与|负责|接触|展示|涉及|从事|完成|独立)|"
        r"不会|不能胜任|没做过|没参与|未曾|没有|缺乏|缺少|尚无|暂无|并无|无.{0,10}(?:证据|经历|经验|证明)|不具备|"
        r"待(?:确认|补|核|填|查|沟通)|请补|他人|另一位|非本人|他方|由同事|由他人|同事负责|"
        r"计划(?:负责|开展|完成|在|将|学习|尝试|参与)|打算|拟做|将来|假设|待选|未披露", value
    ):
        return False
    parts = re.split(r"[:;,|。]", value, maxsplit=1)
    return (len(parts) == 2 and known(parts[1]) and len(parts[1].strip()) >= 4
            and bool(re.match(r"^(?:经历|简历|本人确认|本人项目|本人补充|实习|课程项目|作品|e[0-9])",parts[0]))
            and not re.search(r"官网|企业介绍|招聘页|职位描述|展商|岗位要求", parts[0]))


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
        check(p.scheme in ("https", "http") and p.hostname and p.username is None and
              p.password is None and not re.search(r"[\s\\\x00-\x1f]", u), "链接须为不含凭据的公开招聘原页")
        try:
            usable = (p.port != 0 and not p.netloc.endswith(":") and
                      (p.path.strip("/") or p.query or p.fragment.strip("/")))
        except ValueError:
            usable = False
        if not usable:
            s["链接"] = ""
    when = s["查询日期"]
    if when:
        check(dt.date.fromisoformat(when) <= today, "查询日期不能晚于本轮核验日")
    s["状态"] = status
    return s


CLOSED = re.compile(r"已关闭|停止招聘|已下线|已过期|已失效|职位失效|不再招聘|暂停招聘|招聘结束|已招满|已截止|已撤销|招聘已结束")
OPEN = re.compile(r"正在招聘|仍在招|招聘中|接受申请|立即申请|职位开放")


def reliable(s, today):
    quote = s["原文"]
    if s["查询日期"] != today.isoformat() or not s["链接"] or not known(quote):
        return False
    if norm(quote).strip(" 。.") in {"在招", "已关闭", "招聘中", "开放", "关闭", "已下线"}:
        return False
    if re.search(r"搜索摘要|搜索结果页|仅摘要|未核实|未经核验|未核验|无法访问|仅供参考|推测|待核实|示意|页面打不开",quote):
        return False
    return not (CLOSED.search(quote) if s["状态"]=="在招" else OPEN.search(quote))


def classify(j, today):
    sources = j["来源"]
    reported = {s["状态"] for s in sources if s["状态"] != UNKNOWN}
    verified = {s["状态"] for s in sources if reliable(s, today)}
    conflicting = any((s["状态"] == "在招" and CLOSED.search(s["原文"])) or
                      (s["状态"] == "已关闭" and OPEN.search(s["原文"])) for s in sources)
    status = ("来源冲突" if len(reported) > 1 or conflicting else
              "在招" if "在招" in verified else "已关闭" if "已关闭" in verified else UNKNOWN)
    j["在招状态"] = status
    hard = j["硬条件"]
    check(hard in ("符合", "不符", "待确认"), "硬条件请填符合、不符或待确认")
    pending = list(j.pop("_issues"))
    if not j.pop("_positive"):
        pending.append("待核本人经历的出处和具体动作")
    if status != "在招":
        pending.append("来源冲突，复核招聘原页" if status == "来源冲突" else "缺本轮可核对的具体招聘原页、日期或原文")
    if hard != "符合":
        pending.append("硬条件尚待核对")
    for k in ("城市", "岗位类型", "招聘类型", "必须满足", "简历证据", "分组依据"):
        if not known(j[k]):
            pending.append("待补" + k)
    if not known(j["职责"]) and not j["待确认条件"] and not any(
            norm(j["必须满足"]) in norm(s["原文"]) for s in sources):
        pending.append("请核对职责与必需项的原文对应关系")
    if j["待确认条件"] not in ("", "无", "无待确认条件"):
        pending.append(j["待确认条件"])
    if status == "来源冲突" or (status == "已关闭" and any("多个岗位编号" in x for x in pending)):
        group, why = GROUPS[1], "。".join(unique(pending))
    elif status == "已关闭" or hard == "不符":
        group = GROUPS[2]
        why = "本轮原页记录为已关闭" if status == "已关闭" else "硬条件明确不符"
        if hard == "不符":
            check(known(j["分组依据"]), "请写明哪项硬条件不符")
    elif pending:
        group, why = GROUPS[1], "，".join(pending)
    else:
        group, why = GROUPS[0], "提交的本轮原页记录为在招，已列条件和经历依据，投递前请复核"
    j["建议分组"] = group
    j["理由"] = "。".join(unique([why, j["分组依据"]]))
    for k in JOB + NOTES:
        if not j[k]:
            j[k] = {"薪资原文": "未披露", "待确认条件": "未记录", "能力缺口": "待确认"}.get(k, UNKNOWN)


# Prefer stable identity. Unknown values may add detail but must not bridge two distinct roles.
SPLIT = ("岗位类型", "招聘类型", "职责", "学历", "专业", "经验", "语言", "必须满足")


def identity(v):
    return norm(v) if known(v) else ""


def same_listing(a, b):
    left, right = identity(a["岗位标识"]), identity(b["岗位标识"])
    if left and right:
        return left == right
    links = {v["链接"] for v in a["来源"] if v["链接"]}
    if any(v["链接"] in links for v in b["来源"]):
        return True
    return not left and not right and all(identity(a[k]) == identity(b[k]) for k in SPLIT)


def differs(a, b, key):
    return known(a[key]) and known(b[key]) and norm(a[key]) != norm(b[key])


def combine(job, raw):
    for k in JOB:
        if not known(job[k]) and known(raw[k]):
            job[k] = raw[k]
        elif k in ("薪资原文", "优先考虑") and differs(job,raw,k):
            job[k] = " ｜ ".join(unique(job[k].split(" ｜ ") + [raw[k]]))
            job["_issues"].append(k + "有多种说法")
    if job["硬条件"] != raw["硬条件"]:
        job["硬条件"] = "待确认"
    for k in NOTES:
        if k == "硬条件":
            continue
        if raw[k] and raw[k] != job[k]:
            if k == "待确认条件" and raw[k] in ("无", "无待确认条件"):
                continue
            job[k] = " ｜ ".join(unique([job[k], raw[k]]))
    job["_positive"] = job["_positive"] or raw["_positive"]
    for src in raw["来源"]:
        if src not in job["来源"]:
            job["来源"].append(src)


def reconcile(records):
    # Work per company and title. Check fuller rows first so a sparse row
    # cannot silently join the first of two conflicting specialisations.
    groups = []
    records.sort(key=lambda r: (
        not bool(identity(r["岗位标识"])), -sum(known(r[k]) for k in SPLIT + ("城市",)),
        json.dumps(r, sort_keys=True, ensure_ascii=False)))
    by_url = {}
    for r in records:
        code = identity(r["岗位标识"])
        if code:
            for source in r["来源"]:
                if source["链接"]:
                    by_url.setdefault((identity(r["城市"]),source["链接"]),set()).add(code)
    for row in records:
        city = identity(row["城市"])
        codes = set()
        for source in row["来源"]:
            codes.update(by_url.get((city,source["链接"]), ()))
        if not identity(row["岗位标识"]) and len(codes)>1:
            for r in [row]+[g for g in groups if identity(g["城市"])==city and identity(g["岗位标识"]) in codes]:
                r["_issues"].append("多个岗位编号共用来源，先确认对应关系")
            groups.append(row)
            continue
        choices = []
        for job in groups:
            if differs(row, job, "城市") or not same_listing(row, job):
                continue
            if any(differs(job,row,k) for k in SPLIT) or bool(identity(job["城市"])) != bool(identity(row["城市"])):
                for r in (row, job):
                    r["_issues"].append("同一编号或链接有不同岗位条件，请核对各自原页")
                continue
            choices.append(job)
        if len(choices) == 1:
            combine(choices[0], row)
            choices[0]["_issues"].extend(row["_issues"])
        else:
            if choices:
                for r in [row] + choices:
                    r["_issues"].append("岗位归属有歧义，请补齐条件后再合并")
            groups.append(row)
    for job in groups:
        # Name and city alone do not establish that a numbered and an
        # unnumbered posting from different sources are the same vacancy.
        if identity(job["岗位标识"]):
            continue
        for other in groups:
            if (identity(other["岗位标识"]) and not differs(job,other,"城市")
                    and not any(differs(job,other,k) for k in SPLIT)):
                for r in (job,other):
                    r["_issues"].append("同名岗位缺少可对应的编号或链接，先核对是否同一岗位")
    return groups


def check_titles(jobs):
    identities = {}
    for j in jobs:
        code = identity(j["岗位标识"])
        anchors = [("id",code)] if code else []
        anchors += [("url",s["链接"]) for s in j["来源"] if s["链接"]]
        for anchor in anchors:
            key = (j["公司全称"], identity(j["城市"]), anchor)
            identities.setdefault(key,[]).append(j)
    for related in identities.values():
        if len({norm(j["岗位名称"]) for j in related})>1:
            for j in related:
                j["_issues"].append("相同编号或原页对应不同岗位名，需核对")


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
        check(raw["硬条件"] in ("符合","不符","待确认"),"硬条件请填符合、不符或待确认")
        if raw["硬条件"] == "不符":
            check(known(raw["分组依据"]), "请写明哪项硬条件不符")
        raw.update(来源=[], _issues=[], _positive=has_action(raw["简历证据"]))
        if raw["简历证据"] and not raw["_positive"]:
            raw["_issues"].append("经历缺少正向依据或与其他材料矛盾，请本人确认")
        for item in src:
            if item not in raw["来源"]:
                raw["来源"].append(item)
        roles.setdefault((name,norm(raw["岗位名称"])), []).append(raw)
    merged = [job for bucket in roles.values() for job in reconcile(bucket)]
    check_titles(merged)
    for j in merged:
        classify(j, today)
    ordered = sorted(merged, key=lambda j: GROUPS.index(j["建议分组"]))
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
