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
        if date.fromisoformat(when) > date.today():
            return False
        return (parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username
                and not re.search(r"\s", url) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", when))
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
    verified = set()
    for jid, jd in jds.items():
        ref(roles, jd.get("role"), f"JD {jid}.role")
        check(jd["kind"] in ("real", "model"), f"JD {jid}.kind 应为 real 或 model")
        if verified_record(jd):
            verified.add(jd["role"])
    for rid, role in roles.items():
        ref(companies, role.get("company"), f"岗位 {rid}.company")
        check(role["status"] in ("potential", "historical", "verified"), f"岗位 {rid}.status 无效")
        check(role["status"] != "verified" or rid in verified,
              f"岗位 {rid} 标为 verified，缺同岗 real JD、有效网址或核验日期 YYYY-MM-DD")
    for qid, req in reqs.items():
        ref(jds, req.get("jd"), f"要求 {qid}.jd")
    matched = set()
    for loc, m in rows(case, "matches", "level"):
        ref(reqs, m.get("requirement"), loc + ".requirement")
        matched.add(m["requirement"])
        ids, rewrite = m.get("evidence"), m.get("rewrite", "")
        check(isinstance(ids, list) and isinstance(rewrite, str), f"{loc} 需要证据 ID 数组和改写文本")
        check(m["level"] in ("direct", "transfer", "gap"), f"{loc}.level 无效")
        if m["level"] == "gap":
            check(not ids and rewrite.strip() in ("", "[待补充]"), f"{loc} 缺口不得附证据或写成成果")
        else:
            check(ids and rewrite.strip() not in ("", "[待补充]"), f"{loc} 缺少证据或改写文本")
            for eid in ids:
                ref(evidence, eid, loc + ".evidence")
    for loc, q in rows(case, "questions", "text"):
        ref(roles, q.get("role"), loc + ".role")
        req = ref(reqs, q.get("requirement"), loc + ".requirement")
        check(q["role"] == jds[req["jd"]]["role"], f"{loc} 引用了其他岗位的要求")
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
