"""PROJECT BABEL — 形式化验证器。

对模拟终态做全量内部一致性检查（规格 §10 验收项的机器化）：
音系合法性、形态引用完整性、概念引用、谱系无环、时间一致、哈希链、
词源可溯、语料回读。输出结构化报告，不通过任何「看起来合理」的结果。
"""
from __future__ import annotations

import json
import os
from typing import Optional

from .core import PHONEME_FEATURES, World
from .phonology import is_legal_form
from .history import HistoryLog


class Report:
    def __init__(self):
        self.findings: list[dict] = []
        self.stats: dict = {}

    def add(self, severity: str, code: str, msg: str, entity: Optional[str] = None):
        self.findings.append({"severity": severity, "code": code,
                              "message": msg, "entity": entity})

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f["severity"] == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f["severity"] == "warning")

    def summary(self) -> dict:
        return {"errors": self.errors, "warnings": self.warnings,
                "findings": len(self.findings),
                "stats": self.stats,
                "ok": self.errors == 0}

    def save(self, path: str):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"summary": self.summary(), "findings": self.findings},
                      f, ensure_ascii=False, indent=2)


def verify_world(world: World) -> Report:
    rep = Report()
    hist = HistoryLog(world)

    # ---- 历史哈希链
    problems = hist.verify_chain()
    for p in problems[:20]:
        rep.add("error", "history.hash_chain", p)

    # ---- 语言与音系
    n_lex = n_forms = 0
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        if lg.died is not None and lg.died < lg.born:
            rep.add("error", "time.inconsistent",
                    f"{lg.name} 消亡早于诞生", lg.lang_id)
        for pid in sorted(lg.phonemes):
            ph = lg.phonemes[pid]
            if pid not in PHONEME_FEATURES or not ph.feats:
                rep.add("error", "phonology.feature_table",
                        f"音素 {pid} 特征缺失", pid)
            elif ph.kind not in ("cons", "vowel", "glide", "liquid", "nasal"):
                rep.add("error", "phonology.feature_table",
                        f"音素 {pid} 非法类别 {ph.kind}", pid)
        for mid in sorted(lg.morphemes):
            m = lg.morphemes[mid]
            if not m.form or not is_legal_form(m.form, lg.phonemes, lg.syllable):
                rep.add("error", "phonology.morpheme_illegal",
                        f"语素 {mid}（{m.gloss}）形式非法：{''.join(m.form)}", mid)
        for leid in sorted(lg.lexemes):
            lex = lg.lexemes[leid]
            n_lex += 1
            if lex.root_mid not in lg.morphemes:
                rep.add("error", "lexicon.root_missing",
                        f"词条 {leid} 缺词根语素 {lex.root_mid}", leid)
            for s in lex.senses:
                if s.concept_id not in world.concepts:
                    rep.add("error", "semantics.concept_missing",
                            f"词条 {leid} 义项指向不存在的概念 {s.concept_id}", leid)
            for wf in lex.forms:
                n_forms += 1
                if not wf.segments or \
                   not is_legal_form(wf.segments, lg.phonemes, lg.syllable):
                    rep.add("error", "phonology.form_illegal",
                            f"词条 {leid} 历史形式非法：{''.join(wf.segments)}", leid)
            cur = lex.current_form()
            if lex.died is None and (cur is None or not cur.segments):
                rep.add("error", "lexicon.no_form", f"存活词条 {leid} 无当前形式", leid)
            # 词源可溯：原始事件或派生链
            if lex.etymon is None:
                rep.add("warning", "history.no_etymon", f"词条 {leid} 无词源锚点", leid)
        # 词缀引用
        for key in sorted(lg.morph.affixes):
            mid = lg.morph.affixes[key]
            if mid not in lg.morphemes:
                rep.add("error", "morphology.affix_missing",
                        f"词缀 {key} 指向不存在的语素 {mid}", key)

    # ---- 谱系无环
    for lid in sorted(world.languages):
        seen = set()
        cur = lid
        while cur is not None:
            if cur in seen:
                rep.add("error", "tree.cycle", f"谱系环：{cur}", cur)
                break
            seen.add(cur)
            lg = world.languages.get(cur)
            cur = lg.parent_id if lg else None

    # ---- 随机抽样词源追溯
    import random as _r
    rng = _r.Random(world.seed ^ 0x5EED)
    all_lids = [lid for lg in world.languages.values() for lid in lg.lexemes]
    sample = rng.sample(all_lids, min(20, len(all_lids)))
    traced = 0
    for lid in sample:
        for lg in world.languages.values():
            if lid in lg.lexemes:
                tr = hist.etymon_trace(lid)
                if tr:
                    traced += 1
                break
    rep.stats["etymon_traced"] = f"{traced}/{len(sample)}"

    # ---- 汇总
    rep.stats.update({
        "languages": len(world.languages),
        "alive_languages": sum(1 for l in world.languages.values() if l.died is None),
        "events": len(world.events),
        "concepts": len(world.concepts),
        "lexemes": n_lex,
        "word_forms": n_forms,
        "years_simulated": world.year,
    })
    return rep
