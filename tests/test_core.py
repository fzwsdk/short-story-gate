import unittest

from short_story_gate.core import analyse, count_chars, find_paywall, repeated_shingles


class TestCore(unittest.TestCase):
    def test_count_chars_ignores_whitespace(self):
        self.assertEqual(count_chars("你 好\n世界"), 4)

    def test_find_paywall_percent(self):
        text = "甲" * 35 + "【付费点】" + "乙" * 65
        percent, _context, offset = find_paywall(text)
        self.assertEqual(percent, 35.0)
        self.assertGreater(offset, 0)

    def test_no_paywall_marker(self):
        percent, _context, offset = find_paywall("没有标记的正文")
        self.assertIsNone(percent)
        self.assertEqual(offset, -1)

    def test_keyword_missing_in_free_part_warns(self):
        text = "开头没有卖点。" * 20 + "【付费点】" + "弹幕出现了。" * 20
        report = analyse(text, keywords=["弹幕"], target_min=10, target_max=100000)
        self.assertEqual(report.keyword_hits_free["弹幕"], 0)
        self.assertTrue(any("弹幕" in w for w in report.warnings))

    def test_repeated_shingles_detects_padding(self):
        text = "他跪在地上求她原谅。" * 6
        self.assertTrue(repeated_shingles(text))

    def test_chapters_split(self):
        text = "第一章 开始\n正文。\n第二章 继续\n正文。"
        report = analyse(text, target_min=1, target_max=100000)
        self.assertEqual(len(report.chapters), 2)


if __name__ == "__main__":
    unittest.main()
