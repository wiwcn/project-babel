import json
import os
import re
import tempfile
import unittest

from babel.core import canonical_json
from babel.engine import run_simulation
from babel.exporters import _lang_dict
from babel.webui import build_viewer_data, export_viewer, render_viewer_html


def _world_sig(w):
    return canonical_json([_lang_dict(w, k) for k in sorted(w.languages)] +
                          [[e.eid, e.hash] for e in w.events])


def _embedded(html):
    m = re.search(
        r'<script id="babel-data" type="application/json">(.*?)</script>',
        html, re.S)
    assert m, "页面缺少数据脚本"
    return json.loads(m.group(1))


class TestWebUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = run_simulation(seed=8, years=3000, outdir=None)

    def test_data_shape(self):
        data = build_viewer_data(self.world, 3000)
        self.assertEqual(data["meta"]["seed"], 8)
        self.assertEqual(data["meta"]["years"], 3000)
        self.assertTrue(data["languages"])
        for lg in data["languages"]:
            for key in ("name", "phonemes", "morph", "affixes", "syntax",
                        "words", "sentences"):
                self.assertIn(key, lg)
        sentences = [s for lg in data["languages"] for s in lg["sentences"]]
        self.assertTrue(sentences)
        for s in sentences:
            self.assertTrue(s["text"])
            self.assertTrue(s["gloss"])
            self.assertTrue(s["tokens"])
            self.assertTrue(all(t["gloss"] for t in s["tokens"]))
        words = [w for lg in data["languages"] for w in lg["words"]]
        self.assertTrue(words)
        self.assertIn("glossary", data)
        self.assertTrue(data["glossary"].get("water") == "水")
        self.assertGreater(len(data["glossary"]), 300)
        self.assertTrue(all("concept_id" in w for w in words))
        self.assertTrue(all(w.get("concept_zh") for w in words))
        self.assertTrue(any(lg["died"] is None for lg in data["languages"]))

    def test_render_embeds_data_and_ui_shell(self):
        html = render_viewer_html(build_viewer_data(self.world, 3000))
        self.assertNotIn("__BABEL_DATA_JSON__", html)
        for marker in ('id="view"', 'data-view="words"', 'data-view="sentences"',
                       'data-view="grammar"', 'data-view="maker"', 'data-view="generator"',
                       'id="drawer"', 'PROJECT BABEL', '巴别印刷所'):
            self.assertIn(marker, html)
        self.assertIn('closebtn").addEventListener("click", closeDrawer)', html)
        data = _embedded(html)
        self.assertEqual(data["meta"]["years"], 3000)
        self.assertEqual(len(data["languages"]), len(self.world.languages))

    def test_export_deterministic_and_side_effect_free(self):
        before = _world_sig(self.world)
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, "one.html")
            p2 = os.path.join(td, "two.html")
            export_viewer(self.world, p1, 3000)
            export_viewer(self.world, p2, 3000)
            with open(p1, "rb") as f:
                raw1 = f.read()
            with open(p2, "rb") as f:
                raw2 = f.read()
            self.assertEqual(raw1, raw2)
            self.assertTrue(len(raw1) > 10_000)
        self.assertEqual(before, _world_sig(self.world),
                         "导出不得改变世界状态")

    def test_same_seed_same_page(self):
        a = run_simulation(seed=21, years=1500, outdir=None)
        b = run_simulation(seed=21, years=1500, outdir=None)
        ha = render_viewer_html(build_viewer_data(a, 1500))
        hb = render_viewer_html(build_viewer_data(b, 1500))
        self.assertEqual(ha, hb)

    def test_payload_escaping(self):
        html = render_viewer_html({"evil": "</script><img src=x>"})
        marker = 'type="application/json">'
        start = html.index(marker) + len(marker)
        payload = html[start:html.index("</script>", start)]
        self.assertIn("<\\/script>", payload)
        self.assertNotIn("</script>", payload)
        self.assertEqual(_embedded(html)["evil"], "</script><img src=x>")


if __name__ == "__main__":
    unittest.main()
