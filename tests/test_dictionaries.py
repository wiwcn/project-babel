import os
import tempfile
import unittest

from babel.engine import run_simulation
from babel.exporters import export_markdown


class TestBilingualDictionaries(unittest.TestCase):
    def test_en_zh_indices(self):
        w = run_simulation(seed=8, years=2500, outdir=None)
        with tempfile.TemporaryDirectory() as td:
            export_markdown(w, td, 2500)
            with open(os.path.join(td, "DICTIONARY_EN.md"), encoding="utf-8") as f:
                en = f.read()
            with open(os.path.join(td, "DICTIONARY_ZH.md"), encoding="utf-8") as f:
                zh = f.read()

        self.assertIn("# 英-生成语词典", en)
        self.assertIn("# 中-生成语词典", zh)
        # 两种语言顺序下，同一个概念行都要存在
        self.assertRegex(en, r"\| water \| 水 \|")
        self.assertRegex(zh, r"\| 水 \| water \|")
        # 中文在英文列旁、英文在中文列旁
        self.assertIn("| English | 中文 | 词性 |", en)
        self.assertIn("| 中文 | English | 词性 |", zh)
        # 语言列表头包含语言名（含消亡标注）
        for name in [lg.name for lg in w.languages.values()]:
            self.assertIn(name, zh)
        if any(lg.died is not None for lg in w.languages.values()):
            self.assertIn("（亡）", zh)
        sep = "|" + "---|" * (len(w.languages) + 3)
        self.assertIn(sep, en)
        self.assertIn(sep, zh)

    def test_rows_sorted_and_complete(self):
        w = run_simulation(seed=8, years=2500, outdir=None)
        with tempfile.TemporaryDirectory() as td:
            export_markdown(w, td, 2500)
            with open(os.path.join(td, "DICTIONARY_ZH.md"), encoding="utf-8") as f:
                zh_lines = f.read().splitlines()
        rows = [l for l in zh_lines if l.startswith("| ") and "---" not in l]
        # 表头 + 每个概念一行
        self.assertEqual(len(rows) - 1, len(w.concepts))
        first_col = [r.split(" | ")[0].lstrip("| ") for r in rows[1:]]
        self.assertEqual(first_col, sorted(first_col,
                                           key=lambda s: s.encode("gb2312",
                                                                  "replace")))


if __name__ == "__main__":
    unittest.main()
