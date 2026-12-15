"""Core checks for Chinese short-story drafts before submission.

The tool measures what can be measured (length, paywall position, dialogue
ratio, repeated passages, number ledger) and flags what a human still has
to judge (whether the cut lands on an emotional peak, whether the title's
selling point is visible in the free portion). It never rewrites the draft.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

PAYWALL_MARKERS = ("【付费点】", "[付费点]", "---付费---")
CHAPTER_RE = re.compile(r"^\s*(第[一二三四五六七八九十百零\d]+[章节回]|Chapter\s+\d+)\b.*$", re.M)
AMOUNT_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:万|千|百)?\s*(?:元|块|岁|年|月|日|天|小时|分钟|%|％)"
    r"|[零一二三四五六七八九十百千万两]+(?:元|块|岁|年|个月|天|小时|分钟)"
)
DIALOGUE_RE = re.compile(r"[“「『]([^”」』]*)[”」』]")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def count_chars(text: str) -> int:
    """Count non-whitespace characters, the usual 网文 字数 convention."""
    return len(re.sub(r"\s", "", text))


def count_cjk(text: str) -> int:
    return len(CJK_RE.findall(text))


@dataclass
class Chapter:
    title: str
    chars: int


@dataclass
class Report:
    total_chars: int
    cjk_chars: int
    chapters: list = field(default_factory=list)
    paywall_percent: float | None = None
    paywall_context: str = ""
    suggested_cuts: dict = field(default_factory=dict)
    dialogue_ratio: float = 0.0
    long_paragraphs: list = field(default_factory=list)
    repeated: list = field(default_factory=list)
    number_ledger: list = field(default_factory=list)
    keyword_hits_free: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)


def split_chapters(text: str) -> list:
    matches = list(CHAPTER_RE.finditer(text))
    if not matches:
        return [Chapter("全文", count_chars(text))]
    chapters = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chapters.append(Chapter(m.group(0).strip(), count_chars(text[m.start():end])))
    return chapters


def find_paywall(text: str):
    """Return (percent, context, char_offset) for an explicit paywall marker."""
    for marker in PAYWALL_MARKERS:
        idx = text.find(marker)
        if idx >= 0:
            before = count_chars(text[:idx])
            total = count_chars(text) - count_chars(marker)
            percent = round(before / total * 100, 1) if total else 0.0
            context = text[max(0, idx - 60):idx].replace("\n", " ")[-60:]
            return percent, context, idx
    return None, "", -1


def suggested_cut(text: str, percent: int) -> str:
    """Snippet around the position where a cut at `percent` would fall."""
    for marker in PAYWALL_MARKERS:
        text = text.replace(marker, "")
    flat = re.sub(r"\s", "", text)
    pos = int(len(flat) * percent / 100)
    return flat[max(0, pos - 40):pos] + " ⏸ " + flat[pos:pos + 40]


def repeated_shingles(text: str, size: int = 12, min_count: int = 3) -> list:
    """Repeated 12-char shingles: a cheap signal for padded/replayed scenes."""
    flat = re.sub(r"[\s，。！？、；：“”「」『』…—·]", "", text)
    counts = Counter(flat[i:i + size] for i in range(max(0, len(flat) - size + 1)))
    hits = [(s, c) for s, c in counts.items() if c >= min_count]
    return sorted(hits, key=lambda x: -x[1])[:10]


def number_ledger(text: str, limit: int = 40) -> list:
    """Every amount/age/date with a little context, to eyeball consistency."""
    rows = []
    for m in AMOUNT_RE.finditer(text):
        start = max(0, m.start() - 18)
        rows.append(text[start:m.end() + 18].replace("\n", " "))
        if len(rows) >= limit:
            break
    return rows


def analyse(text: str, keywords=None, target_min: int = 8000,
            target_max: int = 25000) -> Report:
    total = count_chars(text)
    percent, context, offset = find_paywall(text)
    free_text = text[:offset] if offset >= 0 else text[: int(len(text) * 0.35)]

    dialogue_chars = sum(len(d) for d in DIALOGUE_RE.findall(text))
    paragraphs = [p for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    long_paras = [count_chars(p) for p in paragraphs if count_chars(p) > 300]

    report = Report(
        total_chars=total,
        cjk_chars=count_cjk(text),
        chapters=split_chapters(text),
        paywall_percent=percent,
        paywall_context=context,
        suggested_cuts={p: suggested_cut(text, p) for p in (30, 35, 40)},
        dialogue_ratio=round(dialogue_chars / total, 3) if total else 0.0,
        long_paragraphs=long_paras,
        repeated=repeated_shingles(text),
        number_ledger=number_ledger(text),
        keyword_hits_free={k: free_text.count(k) for k in (keywords or [])},
    )

    if total < target_min:
        report.warnings.append(f"字数 {total} 低于目标下限 {target_min}")
    if total > target_max:
        report.warnings.append(f"字数 {total} 高于目标上限 {target_max}")
    if percent is None:
        report.warnings.append("未找到付费点标记（可用【付费点】标出），已按 35% 估算免费部分")
    elif percent < 25 or percent > 50:
        report.warnings.append(f"付费点在 {percent}%，常见试读区间为 30%–50%，请确认卡点是否在情绪峰值")
    for k, hits in report.keyword_hits_free.items():
        if hits == 0:
            report.warnings.append(f"卖点词「{k}」在免费部分未出现，读者看不见标题承诺")
    if report.repeated:
        report.warnings.append("存在多处重复片段，后半可能注水或复读场面，请逐条核对")
    if long_paras:
        report.warnings.append(f"有 {len(long_paras)} 个段落超过 300 字，手机阅读建议拆分")
    if report.dialogue_ratio < 0.08:
        report.warnings.append("对话占比偏低，场景感可能不足（纯叙述/总结偏多）")
    return report


def render_markdown(report: Report) -> str:
    lines = [
        "# 短篇投稿自查报告",
        "",
        f"- 总字数（不含空白）：{report.total_chars}",
        f"- 汉字数：{report.cjk_chars}",
        f"- 对话占比：{report.dialogue_ratio:.1%}",
    ]
    if report.paywall_percent is not None:
        lines.append(f"- 付费点位置：{report.paywall_percent}%（卡点前：…{report.paywall_context}）")
    lines += ["", "## 章节字数", ""]
    lines += [f"- {c.title}：{c.chars} 字" for c in report.chapters]
    lines += ["", "## 参考卡点（30% / 35% / 40% 处原文）", ""]
    lines += [f"- {p}%：{snippet}" for p, snippet in report.suggested_cuts.items()]
    if report.keyword_hits_free:
        lines += ["", "## 卖点词在免费部分的出现次数", ""]
        lines += [f"- {k}：{v}" for k, v in report.keyword_hits_free.items()]
    if report.repeated:
        lines += ["", "## 重复片段（注水信号）", ""]
        lines += [f"- 「{s}」× {c}" for s, c in report.repeated]
    if report.number_ledger:
        lines += ["", "## 数字账本（金额/年龄/时间，核对一致性）", ""]
        lines += [f"- …{row}…" for row in report.number_ledger]
    lines += ["", "## 警告", ""]
    lines += [f"- ⚠️ {w}" for w in report.warnings] or ["- 无硬警告；付费点是否卡在情绪峰值仍需人工判断"]
    lines.append("")
    return "\n".join(lines)
