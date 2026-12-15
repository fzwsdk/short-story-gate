"""CLI: python -m short_story_gate 稿件.txt --keywords 弹幕,银镯子"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .core import analyse, render_markdown


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="short-story-gate", description="中文短篇投稿前自查")
    parser.add_argument("file", help="稿件文件（.txt / .md，UTF-8）")
    parser.add_argument("--keywords", default="", help="标题卖点词，逗号分隔，如 弹幕,银镯子")
    parser.add_argument("--min", type=int, default=8000, dest="target_min", help="目标字数下限")
    parser.add_argument("--max", type=int, default=25000, dest="target_max", help="目标字数上限")
    parser.add_argument("--json", action="store_true", help="输出 JSON 而非 Markdown 报告")
    parser.add_argument("-o", "--output", help="把报告写到文件而不是终端")
    args = parser.parse_args(argv)

    text = Path(args.file).read_text(encoding="utf-8")
    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    report = analyse(text, keywords=keywords,
                     target_min=args.target_min, target_max=args.target_max)
    output = (json.dumps(asdict(report), ensure_ascii=False, indent=2)
              if args.json else render_markdown(report))
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        print(output)
    return 1 if report.warnings else 0


if __name__ == "__main__":
    sys.exit(main())
