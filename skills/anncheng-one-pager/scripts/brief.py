"""Generate a print draft and a separate evidence appendix without network access."""
import argparse
import html
import json
import re
from pathlib import Path

TITLES = ("业务判断", "聚焦问题", "行动与权限", "交付与验证", "我能参与的依据", "希望讨论的问题")
FIELDS = ("编号","类型","判断","来源","日期","支持","反证或局限","待核实")
STYLE = """
@page{size:A4;margin:17mm 18mm}
*{box-sizing:border-box}body{max-width:174mm;margin:36px auto;color:#172f41;font:11.5pt/1.56 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
header{border-top:5px solid #146356;border-bottom:1px solid #a7b9bc;padding:10px 0 15px}
h1{font-size:21pt;line-height:1.28;margin:8px 0}h2{font-size:12pt;color:#125c50;margin:0 0 3px}
p{margin:0;white-space:pre-line}section{margin:13px 0;break-inside:avoid}span,small{font-size:10pt;color:#475d69}
section:last-child{padding:10px 0;border-top:2px solid #146356}b{color:#944118;font-size:10pt}
@media screen and (max-width:760px){body{margin:22px}}
@media print{body{margin:0}h2{break-after:avoid}}
"""


def require(test, message):
    if not test:
        raise ValueError(message)


def text(row, k):
    require(isinstance(row,dict) and isinstance(row.get(k),str) and row[k].strip(), "请补充 "+k)
    return row[k].strip()


def build(d, output):
    esc = html.escape
    title, reader, company, role = [esc(text(d,k)) for k in ("标题","读者","目标公司","岗位")]
    evidence = {}
    require(isinstance(d.get("依据表"),list), "缺少依据表")
    for item in d["依据表"]:
        entry = {k:text(item,k) for k in FIELDS}
        key = entry["编号"]
        require(re.fullmatch(r"E[1-9]\d*",key) and key not in evidence, "依据编号须唯一，格式为 E1、E2…")
        require(entry["类型"] in ("事实","推断","假设"), "请区分事实、推断和假设")
        evidence[key] = entry
    body = d.get("正文")
    require(isinstance(body,list) and [text(r,"段落") for r in body]==list(TITLES), "请按空模板核对六个段落")
    page = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            f"<title>{title}</title><style>{STYLE}</style><body>",
            f"<header><span>{company}　/　{role}</span><h1>{title}</h1><p>致 {reader}</p></header>"]
    used = []
    for i,row in enumerate(body):
        content = esc(text(row,"内容"))
        keys = row.get("依据",[])
        require(isinstance(keys,list) and all(isinstance(k,str) and k in evidence for k in keys), "段落包含无法追溯的依据编号")
        if i in (0,1,4):
            require(keys,"请给关键判断、问题和经历标出依据")
        if i == 4:
            require(all(evidence[k]["类型"]=="事实" for k in keys),"个人经历必须由事实支持")
        used.extend(k for k in keys if k not in used)
        types = [t for t in ("推断","假设") if any(evidence[k]["类型"]==t for k in keys)]
        label = "<b>含"+"、".join(types)+"，待验证　</b>" if types else ""
        note = " <small>〔"+" · ".join(keys)+"〕</small>" if keys else ""
        page.append(f"<section><h2>{TITLES[i]}</h2><p>{label}{content}{note}</p></section>")
    page.append("</body></html>")
    appendix = ["依据附录 · 分享前请检查隐私和链接权限"]
    for k in used:
        appendix.append("\n".join(f+"　"+evidence[k][f] for f in FIELDS))
    output.mkdir(parents=True,exist_ok=False)
    (output/"方案正文.html").write_text("\n".join(page),encoding="utf-8")
    (output/"依据附录.txt").write_text("\n\n".join(appendix)+"\n",encoding="utf-8")
    print("已生成草稿与附录。请在 A4 打印预览中核对页数和可读性。")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    try:
        build(json.loads(args.input.read_text(encoding="utf-8-sig")), args.output)
    except (ValueError,OSError) as e:
        p.error(str(e))
