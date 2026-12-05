import unittest

from babel.core import World
from babel.dsl import load_program
from babel.engine import bootstrap, make_config
from babel.gloss_zh import EN_ZH, zh_gloss, zh_sort_key


def boot_world() -> World:
    spec = load_program(None)
    cfg = make_config(3, spec, 100)
    w = World(cfg)
    bootstrap(w, spec)
    return w


class TestGlossZH(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = boot_world()

    def test_every_seed_has_chinese(self):
        import babel.lexicon as L
        missing = [g for g, _, _ in L.SEEDS if zh_gloss(g) == g]
        self.assertEqual(missing, [], f"种子词义缺少中文映射: {missing}")

    def test_all_boot_concepts_nonempty(self):
        for c in self.world.concepts.values():
            self.assertTrue(zh_gloss(c.gloss), f"空中文词义: {c.gloss!r}")

    def test_known_mappings(self):
        cases = {
            "water": "水", "mother": "母亲", "lie_down": "躺下",
            "big-sheep": "大羊", "teach-er": "教者",
            "beautiful-ness": "美丽性", "cause-die": "使死",
            "little-chief-er": "小首领者", "follow-ing": "跟随（动作）",
            "big-face-place": "大脸之地",
        }
        for en, zh in cases.items():
            self.assertEqual(zh_gloss(en), zh)

    def test_unknown_falls_back(self):
        self.assertEqual(zh_gloss("xyzzy-not-a-concept"), "xyzzy-not-a-concept")
        self.assertEqual(zh_gloss(""), "")

    def test_gb2312_pinyin_order(self):
        self.assertEqual(sorted(["水", "爱", "大"], key=zh_sort_key),
                         ["爱", "大", "水"])

    def test_table_size_matches_seeds(self):
        import babel.lexicon as L
        seeds = {g for g, _, _ in L.SEEDS}
        self.assertTrue(seeds <= set(EN_ZH))


if __name__ == "__main__":
    unittest.main()
