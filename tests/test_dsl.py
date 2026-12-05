import unittest

from babel.dsl import (DSLSyntaxError, load_program, normalize, parse_dsl,
                       tokenize)

SAMPLE = """
LANGUAGE Proto-A {
    PHONOLOGY {
        CONSONANTS: p t k m n s
        VOWELS: a i u
        SYLLABLE: (C)V(C)
        STRESS: initial
        TONE: false
    }
    MORPHOLOGY {
        TYPE: AGGLUTINATIVE
        ORDER: SUFFIX
        AFFIX NOUN NUMBER=PLURAL: -na
        AFFIX VERB TENSE=PAST: -ta
    }
    SYNTAX {
        ORDER: SOV
        ADPOSITION: POST
        QUESTION: PARTICLE
    }
    EVOLUTION {
        PHONO_RATE: 1.2
        SOUND_CHANGE {
            TARGET: p
            REPLACEMENT: f
            LEFT: ""
            RIGHT: _i
            PROB: 0.4
            ACTIVE: 0-2000
            PRIORITY: 10
        }
    }
    DIALECT { ENABLED: true GROUPS: 3 SPLIT_THRESHOLD: 5 CONTACT: 0.5 }
    SIMULATION { YEARS: 5000 SEED: 7 }
}
"""


class TestDSL(unittest.TestCase):
    def test_tokenize(self):
        toks = tokenize("A: 1 2\n# comment\nB { }")
        kinds = [t[0] for t in toks]
        self.assertIn("NL", kinds)

    def test_parse_sections(self):
        prog = parse_dsl(SAMPLE)
        self.assertEqual(prog.errors, [])
        self.assertIn("LANGUAGE", prog.sections)
        ph = prog.sections["LANGUAGE"].entries.get("PHONOLOGY")
        self.assertIsNotNone(ph)

    def test_normalize(self):
        spec = load_program(SAMPLE)
        self.assertEqual(spec.errors, [])
        self.assertEqual(spec.language_name, "Proto-A")
        self.assertEqual(spec.phonology["consonants"], ["p", "t", "k", "m", "n", "s"])
        self.assertEqual(spec.syntax["order"], "SOV")
        self.assertEqual(len(spec.sound_changes), 1)
        self.assertEqual(spec.simulation["years"], 5000)
        affs = spec.morphology.get("affixes", [])
        self.assertEqual(len(affs), 2)
        self.assertEqual(affs[0]["val"], "PLUR")

    def test_conflict_warning(self):
        dup = SAMPLE + """
LANGUAGE Proto-B {
    EVOLUTION {
        SOUND_CHANGE { TARGET: p REPLACEMENT: h LEFT: "" RIGHT: _i PROB: 0.3 ACTIVE: 0-100 }
    }
}
"""
        spec = load_program(dup)
        self.assertTrue(any("冲突" in w for w in spec.warnings),
                        f"应检出规则冲突，实际 warnings={spec.warnings}")

    def test_syntax_error(self):
        with self.assertRaises(DSLSyntaxError):
            parse_dsl('LANGUAGE X { PHONOLOGY { STRESS: "a\nb } }')

    def test_hash_boundary_value(self):
        """`#` 作为值时是词界符号；独占一行的 `#` 才是注释。"""
        toks = tokenize("# 注释：中文标点也不再报错\nRIGHT: #\n")
        self.assertEqual([t for t in toks if t[0] == "SYM" and t[1] == "#"],
                         [("SYM", "#", 2)])
        spec = load_program(
            'LANGUAGE X { EVOLUTION { SOUND_CHANGE { TARGET: p REPLACEMENT: f '
            'LEFT: "" RIGHT: # PROB: 0.5 ACTIVE: 0-100 } } }')
        self.assertEqual(spec.errors, [])
        self.assertEqual(spec.sound_changes[0].right, "#")

    def test_line_comment_full_width_punct(self):
        spec = load_program("# 示例：中文注释，含全角标点；\n"
                            "LANGUAGE X { PHONOLOGY { TONE: false } }")
        self.assertEqual(spec.errors, [])

    def test_unknown_key_warns(self):
        spec = load_program("LANGUAGE X { PHONOLOGY { FOO: bar } }")
        self.assertTrue(any("未知键" in w for w in spec.warnings))


if __name__ == "__main__":
    unittest.main()
