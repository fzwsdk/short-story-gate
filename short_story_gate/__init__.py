"""short-story-gate: 中文短篇投稿前自查工具。"""

from .core import Report, analyse, count_chars, find_paywall, render_markdown

__all__ = ["Report", "analyse", "count_chars", "find_paywall", "render_markdown"]
__version__ = "0.1.0"
