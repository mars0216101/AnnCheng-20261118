#!/usr/bin/env python3
"""只读核对求职项目的引用和证据字段，不访问网址或判断内容真伪。"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rows(obj, key, fields):
    data = obj.get(key, [])
    check(isinstance(data, list), f"{key} 应为数组")
    for i, row in enumerate(data):
        loc = f"{key}[{i}]"
        check(isinstance(row, dict), f"{loc} 应为对象")
        for k in fields.split():
            check(isinstance(row.get(k), str) and row[k].strip(), f"{loc}.{k} 缺少有效文本")
        yield loc, row


def valid_id(value):
    return type(value) is int or (isinstance(value, str) and bool(value.strip()))


def index(obj, key, fields):
    result = {}
    for loc, row in rows(obj, key, fields):
        rid = row.get("id")
        check(valid_id(rid) and rid not in result, f"{loc}.id 缺失、无效或重复")
        result[rid] = row
    return result


def ref(table, value, loc):
    check(valid_id(value) and value in table, f"{loc} 指向不存在或无效的 ID")
    return table[value]


def verified_record(jd):
    url, when = jd.get("url"), jd.get("checked_at")
    if jd["kind"] != "real" or not isinstance(url, str) or not isinstance(when, str):
        return False
    try:
        parsed = urlsplit(url)
        if date.fromisoformat(when) != date.today():
            return False
        quote = jd.get("quote")
        if not isinstance(quote,str) or quote.strip() in ("","在招","招聘中","待确认","待补充","未知") or jd.get("state") != "open":
            return False
        if re.search(r"已关闭|停止招聘|已失效|已下线|已过期|不再招聘|暂停招聘|招聘结束|仅搜索摘要|未核实|待核验|待补充", jd["source"]+quote):
            return False
        return (parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None
                and parsed.password is None and parsed.port != 0 and not parsed.netloc.endswith(":")
                and (parsed.path.strip("/") or parsed.query or parsed.fragment.strip("/"))
                and not re.search(r"[\s\\\x00-\x1f]", url) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", when))
    except ValueError:
        return False


def validate(case, catalog=None):
    check(isinstance(case, dict) and any(case.get(k) for k in
          ("companies", "roles", "jds", "requirements", "evidence", "matches", "questions")),
          "case 应为包含至少一条项目记录的对象")
    companies = index(case, "companies", "name")
    if catalog is not None:
        check(isinstance(catalog, dict) and "companies" in catalog, "catalog 缺少 companies")
        master = index(catalog, "companies", "name")
        for cid, c in companies.items():
            source = ref(master, cid, f"公司 {cid}")
            check(source["name"] == c["name"], f"公司 {cid} 与目录名称不一致")
        if not companies:
            companies = master
    roles = index(case, "roles", "title status reason")
    jds = index(case, "jds", "source kind")
    reqs = index(case, "requirements", "text")
    evidence = index(case, "evidence", "source text")
    for qid, req in reqs.items():
        ref(jds, req.get("jd"), f"要求 {qid}.jd")
    matched = set()
    for loc, m in rows(case, "matches", "level"):
        ref(reqs, m.get("requirement"), loc + ".requirement")
        check(m["requirement"] not in matched, f"{loc} 同一要求只能有一个匹配结论，请合并证据，消除冲突")
        matched.add(m["requirement"])
        ids, rewrite = m.get("evidence"), m.get("rewrite", "")
        check(isinstance(ids, list) and isinstance(rewrite, str), f"{loc} 需要证据 ID 数组和改写文本")
        check(m["level"] in ("direct", "transfer", "gap"), f"{loc}.level 无效")
        if m["level"] == "gap":
            check(not ids and rewrite.strip() in ("", "[待补充]"), f"{loc} 缺口不得附证据或写成成果")
        else:
            check(ids and rewrite.strip() not in ("", "[待补充]"), f"{loc} 缺少证据或改写文本")
            check(all(valid_id(x) for x in ids) and len(ids) == len(set(ids)), f"{loc} 无效或重复的证据编号")
            for eid in ids:
                ref(evidence, eid, loc + ".evidence")
    for loc, q in rows(case, "questions", "text"):
        ref(roles, q.get("role"), loc + ".role")
        req = ref(reqs, q.get("requirement"), loc + ".requirement")
        check(q["role"] == jds[req["jd"]]["role"], f"{loc} 引用了其他岗位的要求")
    for eid, record in evidence.items():
        owner = case.get("student_id")
        check(isinstance(owner,str) and owner.strip() and owner == record.get("owner"),
              f"经历 {eid} 缺少当前学员代号或归属不一致，请核对本人材料")
        check(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,23}",owner),f"经历 {eid} 请使用匿名学员代号")
        tags = re.findall(r"(?:学员|学生|代号)\s*[:：]?\s*([A-Za-z0-9_-]+)",record["source"])
        check(all(tag == owner for tag in tags), f"经历 {eid} 来源与学员代号不符")
        check(not re.search(r"另一位|非本人|其他学员|他人简历|公司官网|招聘原页",record["source"])
              and not re.search(r"待补充|无证据|未体现|未提供|缺少证据|没有经验",record["text"]),
              f"经历 {eid} 需要当前学员本人的有效证据")
    verified, closed = set(), set()
    for jid, jd in jds.items():
        role = ref(roles,jd.get("role"),f"JD {jid}.role")
        check(jd["kind"] in ("real","model"),f"JD {jid}.kind 应为 real 或 model")
        if jd["kind"] == "real" and (jd.get("state") == "closed" or re.search(
                r"已关闭|停止招聘|已失效|已下线|已过期|不再招聘|暂停招聘|招聘结束", jd["source"]+str(jd.get("quote","")))):
            closed.add(jd["role"])
        if verified_record(jd):
            city = role.get("city")
            check(isinstance(city,str) and city.strip() not in ("","未知","未提供","待确认","待核验")
                  and city == jd.get("city"), f"JD {jid} 和目标岗位的城市必须明确且一致")
            verified.add(jd["role"])
    for rid, role in roles.items():
        ref(companies, role.get("company"), f"岗位 {rid}.company")
        check(role["status"] in ("potential", "historical", "verified"), f"岗位 {rid}.status 无效")
        if role["status"] == "verified":
            check(rid not in closed, f"岗位 {rid} 有关闭线索，需先核对相反记录")
            check(rid in verified, f"岗位 {rid} 缺当日原页、开放状态、有效链接、地点或摘录，请降为 historical 或补查")
    return f"引用检查通过。岗位 {len(roles)}，要求 {len(reqs)}，未做匹配 {len(reqs) - len(matched)}。内容真伪和在招状态需另核实。"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--catalog", type=Path)
    args = parser.parse_args()
    try:
        print(validate(json.loads(args.case.read_text(encoding="utf-8-sig")),
                       json.loads(args.catalog.read_text(encoding="utf-8-sig")) if args.catalog else None))
    except (ValueError, OSError) as exc:
        sys.exit(f"核对未通过。{exc}")
