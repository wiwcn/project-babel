"""PROJECT BABEL — 语义引擎。

概念层操作：上下位、反义、隐喻/转喻链接；词义变化操作：扩大、缩小、
隐喻迁移、转喻迁移、贬化、褒化、委婉语轮换、专门化。每次变化产生
Sense 记录与结构化事件，可追溯。
"""
from __future__ import annotations

import random
from typing import Optional

from .core import Sense, World
from .lexicon import TABOO, VALENCE


class SemanticEngine:
    def __init__(self, world: World):
        self.world = world

    # ---- 概念层工具
    def _links(self, cid: str) -> list[str]:
        """从反义/上下位/预置隐喻对收集的邻居概念。"""
        w = self.world
        c = w.concepts[cid]
        out = list(c.parents) + list(c.antonyms)
        gloss = c.gloss
        for a, b in _METAPHOR_GLOSSES(w):
            ca, cb = w.concept_by_gloss(a), w.concept_by_gloss(b)
            if ca and cb:
                if ca.cid == cid:
                    out.append(cb.cid)
                elif cb.cid == cid:
                    out.append(ca.cid)
        seen, uniq = set(), []
        for x in out:
            if x not in seen and x in w.concepts:
                seen.add(x)
                uniq.append(x)
        return sorted(uniq)

    def _random_related(self, cid: str, rng: random.Random) -> Optional[str]:
        links = self._links(cid)
        if links:
            return rng.choice(links)
        # 回退：同 ckind 的跨领域概念（弱关联，仍有记录）
        c = self.world.concepts[cid]
        cand = [x.cid for x in sorted(self.world.concepts.values(), key=lambda z: z.gloss)
                if x.ckind == c.ckind and x.domain != c.domain and x.cid != cid]
        return rng.choice(cand) if cand else None

    def _children(self, cid: str) -> list[str]:
        return sorted(x.cid for x in self.world.concepts.values() if cid in x.parents)

    # ---- 词义变化
    def shift(self, lang_id: str, lid: str) -> Optional[str]:
        """对一条词汇执行一次语义变化，返回事件类型名。"""
        w = self.world
        lang = w.languages[lang_id]
        lex = lang.lexemes[lid]
        if lex.died is not None:
            return None
        cur = lex.senses[-1].concept_id
        c = w.concepts[cur]
        rng = w.rng

        op = rng.choice(["broaden", "narrow", "metaphor", "pejoration",
                         "amelioration", "euphemism", "specialize"])
        target = None
        note = ""
        if op == "broaden" and c.parents:
            target = c.parents[0]
            note = "语义扩大（→上位概念）"
        elif op == "narrow":
            ch = self._children(cur)
            if ch:
                target = ch[0]
                note = "语义缩小（→下位概念）"
        elif op == "metaphor":
            target = self._random_related(cur, rng)
            note = "隐喻迁移"
        elif op == "specialize":
            ch = self._children(cur)
            if ch:
                target = rng.choice(ch)
                note = "专门化（→下位）"
        elif op in ("pejoration", "amelioration"):
            val = VALENCE.get(c.gloss, 0)
            want = -1 if op == "pejoration" else 1
            if val != want:
                lex.register = "vulgar" if op == "pejoration" else "formal"
                ev = w.log("semantics.shift", lang_id,
                           f"{c.gloss} 发生{'贬化' if op == 'pejoration' else '褒化'}"
                           f"（{lex.surface()}）",
                           payload={"lid": lid, "op": op})
                return op
        elif op == "euphemism":
            if c.gloss in TABOO or rng.random() < 0.3:
                target = self._random_related(cur, rng)
                note = "委婉语替换"

        if target is None or target == cur or target not in w.concepts:
            return None
        tc = w.concepts[target]
        ev = w.log("semantics.shift", lang_id,
                   f"{c.gloss} → {tc.gloss}（{note}，{lex.surface()}）",
                   payload={"lid": lid, "from": cur, "to": target, "op": op})
        lex.senses.append(Sense(concept_id=target, year_from=w.year, event_id=ev.eid,
                                note=note))
        # 概念分化：原概念保留，新 Sense 挂接目标概念；有时分裂为新词
        if rng.random() < 0.15:
            from .lexicon import add_root_lexeme
            newlex = add_root_lexeme(w, lang, tc)
            w.log("semantics.split", lang_id,
                  f"词义分裂：{lex.surface()} 的新义项独立成词 {newlex.surface()}",
                  payload={"from_lid": lid, "to_lid": newlex.lid})
        return op

    def concept_divergence(self) -> Optional[str]:
        """概念层自身的分化事件：一个概念分裂出子概念（世界范围）。"""
        w = self.world
        cands = [c for c in sorted(w.concepts.values(), key=lambda z: z.gloss)
                 if len(w.concepts[c.cid].parents) < 3]
        if not cands or w.rng.random() > 0.25:
            return None
        parent = w.rng.choice(cands)
        name = f"{parent.gloss}-sub{w.rng.randint(1, 9)}"
        child = w.add_concept(name, parent.domain, parent.ckind, parents=[parent.cid])
        w.log("concept.split", "-",
              f"概念分化：{parent.gloss} → {name}",
              payload={"parent": parent.cid, "child": child.cid})
        return child.cid

    def concept_merge(self) -> Optional[str]:
        w = self.world
        cands = [c for c in sorted(w.concepts.values(), key=lambda z: z.gloss)
                 if c.parents and len(c.parents) >= 1]
        if not cands or w.rng.random() > 0.15:
            return None
        child = w.rng.choice(cands)
        parent_c = w.concepts[child.parents[0]]
        w.log("concept.merge", "-",
              f"概念合并：{child.gloss} 归入 {parent_c.gloss}",
              payload={"child": child.cid, "parent": parent_c.cid})
        return child.cid


def _METAPHOR_GLOSSES(world: World):
    from .lexicon import METAPHOR_PAIRS
    return METAPHOR_PAIRS
