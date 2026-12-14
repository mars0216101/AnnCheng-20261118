#!/usr/bin/env python3
"""Search the question cards shipped with this skill."""

import argparse
from collections import Counter
import json
import math
import re
import sys
import unicodedata
from pathlib import Path


REFERENCES = Path(__file__).resolve().parents[1] / "references"
FILES = ("qa.jsonl", "evidence.jsonl")
# A shared question ending ("怎么选") carries no subject information.
GENERIC = re.compile(r"怎么选(?:择)?|如何选(?:择)?|怎样选(?:择)?|应该选|该选哪|哪个更好|选哪个好|二选一|哪个好")
FILLERS = set("请问 怎么 如何 什么 为什么 能不能 该不该 要不要 哪些 应该 可以 这个 那个 为什么 是否 有没有 我想 怎样 帮我 看看 具体 建议 现在 需要 怎么办 两个 两份 哪个 哪家 更好".split())
TASK_FOCUS = ("简历", "面试", "竞聘", "总助", "出海", "采购", "半导体设备", "evtol", "志愿填报")


def normalize(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def read_cards():
    cards = {}
    for filename in FILES:
        with (REFERENCES / filename).open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    card = json.loads(line)
                    card_id = card["id"]
                    if card_id in cards:
                        raise ValueError("duplicate ID")
                    cards[card_id] = card
                except (KeyError, TypeError, ValueError):
                    raise ValueError(f"{filename} 第 {number} 行格式有误。") from None
    if not cards:
        raise ValueError("问答库为空。")
    return cards


def search_terms(text):
    text = GENERIC.sub(" ", text)
    tokens = set()
    for run in re.findall(r"[\u3400-\u9fff]+|[a-z][a-z0-9-]+", unicodedata.normalize("NFKC", text).casefold()):
        if run[0].isascii():
            tokens.add(run)
            continue
        for size in (2, 3):
            tokens.update(run[i:i + size] for i in range(len(run) - size + 1))
    return tokens - FILLERS


def find_matches(cards, question, limit):
    query = normalize(question)
    wanted = search_terms(question)
    focus = {term for term in TASK_FOCUS if term in query}
    resume_edit = "简历" in focus and any(term in query for term in ("怎么改", "怎么写", "改写", "修改", "润色", "优化"))
    prepared = []
    frequency = Counter()
    for card_id, card in cards.items():
        aliases = set(map(normalize, card["aliases"]))
        names = [card["title"], *card["aliases"]]
        labels = search_terms(" ".join(names)) & wanted
        content = search_terms(" ".join([card["method"], card.get("context", ""), *card["checks"]])) & wanted
        exact = {alias for alias in aliases if len(alias) >= 2 and alias in query and not GENERIC.fullmatch(alias) and alias not in FILLERS}
        title = normalize(card["title"])
        priority = 21 * sum(term in title or term in exact for term in focus)
        if resume_edit and "简历" in title:
            priority += 45
        frequency.update(labels | content)
        prepared.append((card_id, labels, content, exact, priority))

    ranked = []
    weights = {term: math.log1p(len(cards) / count) for term, count in frequency.items()}
    for card_id, labels, content, exact, priority in prepared:
        # A broad body-only resemblance is insufficient to claim a match.
        if not exact and (len(labels) < 2 or not any(len(term) >= 3 for term in labels)):
            continue
        score = 3 * sum(weights[term] for term in sorted(labels))
        score += sum(weights[term] for term in sorted(content - labels))
        score += max((len(alias) for alias in exact), default=0) * 8
        score += priority
        if card_id.startswith("SA-"):
            score += 4
        ranked.append((score, card_id))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    results = []
    seen_origins = set()
    for _, card_id in ranked:
        card = cards[card_id]
        origins = {source["source_id"] for source in card["sources"]}
        if origins and origins <= seen_origins:
            continue
        results.append(card)
        seen_origins.update(origins)
        if len(results) == limit:
            break
    return results


def main():
    parser = argparse.ArgumentParser(description="检索超级安姐随包的程安第二大脑问答卡。")
    parser.add_argument("question", nargs="?", help="问题或检索词")
    parser.add_argument("--id", help="按卡片编号回读")
    parser.add_argument("--topics", action="store_true", help="列出收录题目")
    parser.add_argument("--limit", type=int, choices=range(1, 9), default=5)
    args = parser.parse_args()
    if sum((bool(args.question), bool(args.id), args.topics)) != 1:
        parser.error("请提供一个问题、卡片编号或 --topics。")

    try:
        cards = read_cards()
        if args.topics:
            topics = [
                {key: card[key] for key in ("id", "topic", "title")}
                for card in cards.values()
            ]
            result = {"status": "topics", "total": len(topics), "cards": topics}
        else:
            if args.id:
                card = cards.get(args.id.upper())
                hits = [card] if card else []
            else:
                hits = find_matches(cards, args.question, args.limit)
            result = {"status": "matched" if hits else "not_found", "cards": hits}
    except (KeyError, TypeError, OSError, ValueError) as error:
        print(f"无法读取随包问答库：{error}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
