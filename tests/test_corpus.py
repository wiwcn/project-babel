import unittest

from babel.corpus import gen_dialogue, gen_law, gen_narrative, gen_poetry, \
    gen_record, gen_sentence, parse_text, roundtrip_check
from babel.engine import bootstrap, make_config
from babel.core import World
from babel.dsl import load_program


def boot(seed=11):
    spec = load_program(None)
    cfg = make_config(seed, spec, 300)
    w = World(cfg)
    lang, onto = bootstrap(w, spec)
    return w, lang


class TestCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world, cls.lang = boot()

    def test_sentence_kinds_generate_and_parse(self):
        kinds = ["declarative", "interrogative", "negative", "imperative",
                 "wh_question", "compound"]
        ok = 0
        total = 0
        fails = []
        for kind in kinds:
            for _ in range(10):
                u = gen_sentence(self.world, self.lang, kind)
                if u is None:
                    continue
                total += 1
                res = parse_text(self.world, self.lang, u.text)
                if res["ok"]:
                    ok += 1
                elif len(fails) < 5:
                    fails.append((kind, u.text, res.get("reason")))
        self.assertGreaterEqual(ok / max(1, total), 0.8,
                                f"回读失败样例：{fails}")

    def test_roundtrip_bulk(self):
        r = roundtrip_check(self.world, self.lang, n=60, seed_offset=3)
        self.assertGreaterEqual(r["ok"] / max(1, r["ok"] + r["fail"]), 0.8,
                                f"reason={r['reasons']}")

    def test_special_texts(self):
        for fn in (lambda: gen_narrative(self.world, self.lang, 3),
                   lambda: gen_dialogue(self.world, self.lang, 4),
                   lambda: gen_law(self.world, self.lang, 3),
                   lambda: gen_poetry(self.world, self.lang, lines=3),
                   lambda: [gen_record(self.world, self.lang)]):
            out = fn()
            items = out if isinstance(out, list) else [out]
            self.assertTrue(items and all(t.text for t in items))


if __name__ == "__main__":
    unittest.main()
