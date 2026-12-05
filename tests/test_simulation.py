import json
import unittest

from babel.core import World, canonical_json
from babel.dsl import load_program
from babel.engine import bootstrap, make_config, run_simulation
from babel.history import HistoryLog
from babel.verify import verify_world


def boot(seed=42, years=500):
    spec = load_program(None)
    cfg = make_config(seed, spec, years)
    w = World(cfg)
    lang, onto = bootstrap(w, spec)
    return w, lang, onto


class TestBootstrap(unittest.TestCase):
    def test_initial_language(self):
        w, lang, onto = boot()
        self.assertGreaterEqual(len(lang.phonemes), 8)
        self.assertGreaterEqual(len(lang.lexemes), cfg_min := w.config.lexicon_size * 0.9)
        self.assertGreater(len(lang.morph.affixes), 5)
        self.assertEqual(len(lang.syntax.order), 3)
        rep = verify_world(w)
        self.assertEqual(rep.errors, 0, rep.findings[:5])
        self.assertEqual(len(w.concepts), len(set(c.cid for c in w.concepts.values())))

    def test_ontology_links(self):
        w, lang, onto = boot()
        dog = w.concept_by_gloss("dog")
        self.assertIsNotNone(dog)
        self.assertTrue(any(w.concepts[p].gloss == "animal" for p in dog.parents))
        big = w.concept_by_gloss("big")
        small = w.concept_by_gloss("small")
        self.assertIn(small.cid, big.antonyms)


class TestSimulation(unittest.TestCase):
    def test_short_run(self):
        w = run_simulation(seed=7, years=1200, outdir=None)
        v = w.checkpoints["verify"]
        rt = w.checkpoints["roundtrip"]
        self.assertEqual(v["errors"], 0, v)
        self.assertGreater(rt["ok"], 0)
        self.assertGreater(len(w.events), 50)
        self.assertEqual(HistoryLog(w).verify_chain(), [])

    def test_determinism(self):
        a = run_simulation(seed=99, years=800, outdir=None)
        b = run_simulation(seed=99, years=800, outdir=None)
        ja = canonical_json([canonical_json(x) for x in
                             _langs_snapshot(a)])
        jb = canonical_json([canonical_json(x) for x in
                             _langs_snapshot(b)])
        self.assertEqual(ja, jb, "相同种子必须复现完全相同的结果")
        ea = [e.hash for e in a.events]
        eb = [e.hash for e in b.events]
        self.assertEqual(ea, eb, "事件哈希链必须一致")

    def test_etymon_trace(self):
        w = run_simulation(seed=3, years=2500, outdir=None)
        found = None
        for lid in sorted(w.languages):
            lg = w.languages[lid]
            for leid in sorted(lg.lexemes):
                lex = lg.lexemes[leid]
                if len(lex.forms) > 1:
                    found = (lg.lang_id, leid)
                    break
            if found:
                break
        self.assertIsNotNone(found, "2500 年模拟应产生音变导致的词形变化")
        trace = HistoryLog(w).etymon_trace(found[1])
        self.assertTrue(trace, "必须存在可解释的词源链")
        types = {e.etype for e in trace}
        self.assertIn("phonology.change", types)

    def test_rollback(self):
        w = run_simulation(seed=5, years=1200, outdir=None)
        snap_years = sorted(w.snapshots)
        self.assertTrue(snap_years)
        target = snap_years[len(snap_years) // 2]
        y = w.rollback(target)
        self.assertEqual(y, target)
        self.assertEqual(w.year, target)


def _langs_snapshot(w: World):
    from babel.exporters import _lang_dict
    return [_lang_dict(w, k) for k in sorted(w.languages)]


if __name__ == "__main__":
    unittest.main()
