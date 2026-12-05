import random
import unittest

from babel.core import BabelConfig, Phoneme, SyllableStructure, World
from babel.phonology import (apply_change_to_form, find_matches, gen_syllable,
                             generate_inventory, is_legal_form, make_change,
                             parse_matcher_list, parse_syllable_pattern,
                             repair_form, syllabify)


def _inv():
    cfg = BabelConfig(seed=1, initial_consonants=["p", "t", "k", "m", "n", "s", "f"],
                      initial_vowels=["a", "i", "u"])
    w = World(cfg)
    return w, generate_inventory(w, cfg)


class TestPhonology(unittest.TestCase):
    def test_inventory(self):
        _, inv = _inv()
        self.assertGreaterEqual(len(inv), 8)
        for ph in inv.values():
            self.assertIn(ph.kind, ("cons", "vowel", "glide", "liquid", "nasal"))

    def test_syllable_parse(self):
        s = parse_syllable_pattern("(C)(C)V(C)")
        self.assertEqual(s.onset_max, 2)
        self.assertEqual(s.coda_max, 1)
        self.assertFalse(s.onset_required)
        self.assertEqual(s.describe(), "(C)(C)V(C)")

    def test_gen_and_legality(self):
        w, inv = _inv()
        syl = parse_syllable_pattern("(C)V(C)")
        for _ in range(200):
            form = gen_syllable(w.rng, inv, syl, nsyl=random.randint(1, 2))
            self.assertTrue(is_legal_form(form, inv, syl), f"非法形式 {form}")

    def test_syllabify_reject(self):
        w, inv = _inv()
        syl = parse_syllable_pattern("(C)V")
        self.assertIsNone(syllabify(["p", "t", "k"], inv, syl))  # 无元音
        self.assertIsNotNone(syllabify(["p", "a"], inv, syl))

    def test_matcher_class(self):
        ms = parse_matcher_list("[+voice -nasal]")
        self.assertEqual(ms[0].feats, {"voice": "+", "nasal": "-"})
        self.assertTrue(ms[0].match(["b"], 0))
        self.assertFalse(ms[0].match(["p"], 0))

    def test_change_application(self):
        w, inv = _inv()
        syl = parse_syllable_pattern("(C)V(C)")
        ch = make_change("r1", "p→f/_i", "p", "f", "", "i", 1.0, 0, 100)
        out = apply_change_to_form(ch, ["p", "i", "n"], inv, syl, "initial")
        self.assertEqual(out, ["f", "i", "n"])
        self.assertIsNone(apply_change_to_form(ch, ["p", "a"], inv, syl, "initial"))

    def test_final_boundary(self):
        w, inv = _inv()
        syl = parse_syllable_pattern("(C)V(C)")
        ch = make_change("r2", "n→m/_#", "n", "m", "", "#", 1.0, 0, 100)
        self.assertEqual(find_matches(ch, ["a", "n"]), [(1, 2)])
        self.assertEqual(find_matches(ch, ["a", "n", "a"]), [])

    def test_repair_hiatus(self):
        w, inv = _inv()
        syl = parse_syllable_pattern("(C)V"
                                     "(C)")
        rep = repair_form(["a", "i"], inv, syl)
        self.assertIsNotNone(rep)
        self.assertTrue(is_legal_form(rep, inv, syl))


if __name__ == "__main__":
    unittest.main()
