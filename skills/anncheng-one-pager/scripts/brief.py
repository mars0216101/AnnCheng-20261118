"""Generate a print draft and a separate evidence appendix without network access."""
import argparse
from datetime import date
import unicodedata
import html
import json
import re
from pathlib import Path

TITLES = ("业务判断", "聚焦问题", "行动与权限", "交付与验证", "我能参与的依据", "希望讨论的问题")
FIELDS = ("编号","类型","归属","主体","适用公司","适用岗位","判断","来源","日期","支持","反证或局限","待核实")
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


def only_fields(row, expected, label):
    require(isinstance(row,dict), label+" 应为对象")
    extra = set(row) - set(expected)
    require(not extra, label+" 有未知字段 "+", ".join(sorted(extra)))
    missing = set(expected) - set(row)
    require(not missing, label+" 缺少 "+", ".join(sorted(missing))+"。旧稿先核对原始证据并补齐新版模板，不猜归属。")


def text(row, k):
    require(isinstance(row,dict) and isinstance(row.get(k),str) and row[k].strip(), "请补充 "+k)
    s = row[k].strip()
    check = unicodedata.normalize("NFKC",s)
    placeholder = r"(?:请|待)?(?:填[写入]?|补[充全]?|完善|确认|核验|选)"
    require(not re.search(r"[\[【<《(]"+placeholder+r"(?:此处|资料|姓名|经历|公司|时间|岗位)?[\]】>》)]",check)
            and not re.search(r"[\[【](?:请填写|待补充|请补充|待填写)", check)
            and check.strip(" []【】<>.。,，:()-_—").lower() not in
            ("","待确认","待核实","未核实","请补充","请填写","待补","未知","待选","待核验","待补充",
             "未提供","待填写","填写","tbd","n/a","null","none"), k+" 仍是占位内容")
    require(not re.search(r"(?<!\d)1[3-9](?:[ -]?\d){9}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",check),
            k+" 疑似含联系方式，请脱敏后再导出")
    if k not in ("反证或局限","待核实"):
        require(plain(check) not in {"无","暂无","不详","无证据","未体现","简历未体现","未披露"},k+" 缺乏有效内容")
    return s


def plain(s):
    return re.sub(r"[\s。！？；;!?]+","",unicodedata.normalize("NFKC",s))


def numbers(s):
    return set(re.findall(r"(?<![a-zA-Z])(?:[+-]?\d+(?:\.\d+)?(?:%|万|亿|倍|家|个|次|天|年|单|元|人)?|[零一二三四五六七八九十百千万两]+(?:倍|家|个|次|天|年|单|元|人))",plain(s)))


def read_evidence(d,student,company):
    evidence = {}
    require(isinstance(d.get("依据表"),list), "缺少依据表")
    for i,item in enumerate(d["依据表"],1):
        only_fields(item,FIELDS,f"第 {i} 条依据")
        entry = {k:text(item,k) for k in FIELDS}
        key = entry["编号"]
        require(re.fullmatch(r"E[1-9]\d*",key) and key not in evidence, "依据编号须唯一，格式为 E1、E2…")
        require(entry["类型"] in ("事实","推断","假设"), key+" 请区分事实、推断和假设")
        require(entry["适用公司"] == company,key+" 属于另一目标，请重新核对本公司的材料")
        require(entry["适用岗位"] == d["岗位"].strip(),key+" 岗位已变化，请重查依据与职责")
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["日期"]), key+" 日期应为查阅日 YYYY-MM-DD")
        try:
            day = date.fromisoformat(entry["日期"])
        except ValueError:
            raise ValueError(key+" 日期不存在，请核对原始材料") from None
        require(day <= date.today(),key+" 不能用未来日期作依据")
        kind, who, place = entry["归属"],entry["主体"],entry["来源"]
        require(kind in ("本人","目标公司","外部资料"),key+" 请区分本人、目标公司和外部资料")
        require(plain(place) not in {"简历","网上","官网","网络","公开资料","本人","资料","口述","附件","个人简历"},
                key+" 请写清楚材料、页码、条目、对话确认位置或具体网址")
        if kind == "本人":
            require(who == student and entry["类型"]=="事实",key+" 必须是当前学员的已确认经历")
            require(re.search(r"简历|本人|我的|作品|经历|实习|项目记录|学员确认|亲自确认",place)
                    and not re.search(r"企业介绍|职位要求|招聘原页|其他学员|另一位|他人|产品说明|公司公告",place)
                    and not ("官网" in place and "简历" not in place),
                    key+" 本人经历需要自己的简历、作品定位或本人确认记录")
            owners = re.findall(r"(?:学员|学生|代号)\s*[:：]?\s*([A-Za-z0-9_-]+)",place)
            require(all(v == student for v in owners),key+" 来源与当前学员代号不符")
            personal = plain(entry["判断"])
            require(personal == plain(entry["支持"]),key+" 个人表述须与本人核实的原话逐句一致，请补本人原句")
            require(not re.search(r"未体现|无证据|未(?:参与|做过|负责|完成|执行|主导)|没(?:有|做)|待补充|拟开展|"
                                  r"计划(?:负责|承担|做|开展|完成|组织|参与)|准备(?:负责|开展|参与)|打算|将要",personal)
                    and len(re.sub(r"[\W\d_年月日次个]","",personal))>=2,
                    key+" 请只保留本人实际做过的事")
        else:
            require(who != student and not re.search(r"简历|个人履历|个人作品集",place),key+" 不能用个人经历证明企业事实")
            if kind == "目标公司":
                require(who == company,key+" 目标公司与资料主体不一致")
                if re.search(r"官网|公司公告|产品页",place):
                    require(plain(company) in plain(place),key+" 来源须注明对应的目标公司全称及材料位置")
        evidence[key] = entry
    return evidence


def validate_claim(i,content,items):
    label=TITLES[i]
    require(not re.search(r"[\[〔【(]\s*[Ee]\s*\d+|(?:编号|引用|依据|参见)\s*[:：]?\s*E\d+|(?<!\w)E\d+(?!\w)",
                          unicodedata.normalize("NFKC",content)),label+" 请删除手写引用编号，只填依据数组")
    if i in (0,1):
        require(any(e["归属"] != "本人" for e in items),label+" 需要公司或行业相关依据")
    if i == 0:
        require(any(e["归属"] == "目标公司" and e["类型"] == "事实" for e in items),
                "业务判断至少需要一条目标公司事实。只有假设时请先做验证提纲")
    if i == 4:
        require(all(e["归属"]=="本人" and e["类型"]=="事实" for e in items),"个人经历只能引用当前学员已确认的事实")
        require(plain(content)==plain("".join(e["判断"] for e in items)),"个人经历与本人核实的表述不一致，请逐句核对本人贡献和数字")
    if i != 4:
        require(not re.search(r"(?:我|本人)(?:本人)?(?:曾|已|负责过|独立完成了|主导了|完成了|联系了|取得了|拿到|获取了)",content),
                "过去成果请放到本人依据段逐条核对")
    if i in (0,1):
        concrete = " ".join(e["支持"] for e in items if e["类型"]=="事实" and e["归属"]!="本人")
        # Numerical business results need a factual anchor. Hypothetical targets belong in the plan.
        if re.search(r"\d+(?:[.]\d+)?\s*(?:%|万|亿|单|家|笔|件|倍|元|次|人)",content):
            require(numbers(content) <= numbers(concrete),label+" 业务量和效果数字需要对应的事实原文，计划数字请写在行动段")
    if i in (2,3):
        for clause in re.split(r"[。；;！\n]",content):
            clause = re.sub(r"(?:不得|禁止|不会|不可|不能|避免|绝不)(?:直接|擅自|先行)?(?:读取|获取|联系|导出|查看|使用)", "", clause)
            require(not re.search(r"(?:直接|擅自|立即)(?:读取|获取|使用|导出|查看|联系).{0,12}(?:未授权|无权)|"
                                 r"(?:无需|无须|不必|未获)(?:授权|许可|批准).{0,15}(?:读取|获取|联系|导出|查看|使用)",clause),
                    label+" 需先取得权限，或改用可公开验证的资料")
        require(not re.search(r"(?:已|曾|成功|累计).{0,15}(?:收入|营收|成交|销售额|增长|提升|提高|增加|降低|节省|签约)"
                              r"|(?:保证|承诺).{0,25}(?:%|增长|降低|提升|翻倍)",content),
                label+" 应写未来计划或验收办法，不能承诺收益，已完成业绩须移入本人事实段核对")
    if any(e["类型"] != "事实" for e in items):
        require(not re.search(r"已确定|明确有采购|正在下单|已下单|一定会|保证增长|必然",content),
                label+" 存在待验证判断，请改为验证问题，勿写成已确定事实")


def build(d, output):
    esc = html.escape
    only_fields(d,("学员代号","目标公司","岗位","读者","标题","依据表","正文"),"方案")
    student = text(d,"学员代号")
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,23}",student),"请用匿名学员代号（例如 A-17），不填姓名")
    target = text(d,"目标公司")
    require(not re.fullmatch(r"[Ee]\d+",student),"请勿将证据编号当作学员代号")
    require(student != target,"学员代号与目标公司需分开")
    title, reader, company, role = [esc(text(d,k)) for k in ("标题","读者","目标公司","岗位")]
    evidence = read_evidence(d,student,target)
    body = d.get("正文")
    require(isinstance(body,list) and [text(r,"段落") for r in body]==list(TITLES), "请按空模板核对六个段落")
    page = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            f"<title>{title}</title><style>{STYLE}</style><body>",
            f"<header><span>{company}　/　{role}</span><h1>{title}</h1><p>致 {reader}　<small>草稿 · 事实与权限待本人复核</small></p></header>"]
    used = []
    for i,row in enumerate(body):
        only_fields(row,("段落","内容","依据"),TITLES[i])
        original = text(row,"内容")
        content = esc(original)
        keys = row["依据"]
        require(isinstance(keys,list) and all(isinstance(k,str) and k in evidence for k in keys), "段落包含无法追溯的依据编号")
        keys = list(dict.fromkeys(keys))
        if i in (0,1,4):
            require(keys,"请给关键判断、问题和经历标出依据")
        validate_claim(i,original,[evidence[k] for k in keys])
        used.extend(k for k in keys if k not in used)
        types = [t for t in ("推断","假设") if any(evidence[k]["类型"]==t for k in keys)]
        label = "<b>含"+"、".join(types)+"，待验证　</b>" if types else ""
        note = " <small>〔"+" · ".join(keys)+"〕</small>" if keys else ""
        page.append(f"<section><h2>{TITLES[i]}</h2><p>{label}{content}{note}</p></section>")
    page.append("</body></html>")
    appendix = ["依据附录 · 分享前核对事实、个人贡献和权限。对外分享前请删除内部原件定位。"]
    for k in used:
        item = evidence[k].copy()
        if item["归属"] == "本人":
            item["主体"] = "本人"
            item["来源"] = re.sub(r"(?<![A-Za-z0-9_-])"+re.escape(student)+r"(?![A-Za-z0-9_-])","本人",item["来源"])
        appendix.append("\n".join(f+"　"+item[f] for f in FIELDS))
    output.mkdir(parents=True,exist_ok=False)
    (output/"方案正文.html").write_text("\n".join(page),encoding="utf-8")
    (output/"依据附录.txt").write_text("\n\n".join(appendix)+"\n",encoding="utf-8")
    if sum(len(row["内容"]) for row in body) > 740:
        print("正文较长，可能跨页。请缩短后再用 A4 预览，不要缩小字号或截断。")
    print("已生成草稿与附录。请由本人逐条核查事实、数字、权限与假设，再预览 A4 页数和可读性。")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    try:
        build(json.loads(args.input.read_text(encoding="utf-8-sig")), args.output)
    except (ValueError,OSError) as e:
        p.error(str(e))
