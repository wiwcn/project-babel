"""PROJECT BABEL — 演化引擎。

多尺度事件驱动架构：不同子系统按各自周期触发（音变 40y / 词汇 10y /
语义 35y / 形态 160y / 句法 420y / 新音变提议 700y），避免逐年全量更新，
支持 100,000 年级模拟。所有事件写入哈希链日志，可重放、可回滚。
"""
from __future__ import annotations

from typing import Callable, Optional

from .core import BabelConfig, Event, LanguageState, World
from .dsl import SoundChangeSpec
from .history import HistoryLog
from .lexicon import (DERIVATIONS, Ontology, add_root_lexeme, derive_word,
                      initial_lexicon, kill_word, update_form)
from .morphology import (build_morphology, check_erosion, grammaticalize,
                         mark_irregulars)
from .phonology import (SoundChange, apply_change_to_form, make_change,
                        propose_sound_change)
from .semantics import SemanticEngine

RULE_CAP = 6          # 每门语言并发活跃音变上限
LEX_CAP_FACTOR = 1.7   # 词汇量上限 = 初始 × 因子


class EvolutionEngine:
    def __init__(self, world: World, spec, config: BabelConfig, onto: Ontology):
        self.world = world
        self.spec = spec
        self.config = config
        self.onto = onto
        self.history = HistoryLog(world)
        self.sem = SemanticEngine(world)
        self._rule_serial = 0
        self.dialect_engine = None

    # ---------------------------------------------------------------- 初始化
    def seed_rules(self, lang: LanguageState) -> None:
        """把 DSL 音变规则铺进语言（ACTIVE 为绝对年份窗口）。"""
        for sc in self.spec.sound_changes:
            ch = self._spec_to_change(sc)
            lang.active_rules[ch.rid] = ch

    def _spec_to_change(self, sc: SoundChangeSpec) -> SoundChange:
        rid = f"rule{self._rule_serial:04d}"
        self._rule_serial += 1
        return make_change(
            rid=rid, name=sc.name, target=sc.target, repl=sc.repl,
            left=sc.left, right=sc.right, prob=max(0.01, min(1.0, sc.prob)),
            active_from=sc.active_from, active_to=sc.active_to,
            priority=sc.priority, **sc.flags)

    # ---------------------------------------------------------------- 工具
    def _langs(self) -> list[LanguageState]:
        return [self.world.languages[k] for k in sorted(self.world.languages)]

    def _alive_langs(self) -> list[LanguageState]:
        return [l for l in self._langs() if l.died is None]

    def _new_rule_id(self, lang: LanguageState) -> str:
        self._rule_serial += 1
        return f"rule{self._rule_serial:04d}"

    # ---------------------------------------------------------------- 音系 epoch
    def phonology_epoch(self, lang: LanguageState) -> None:
        w = self.world
        # 清理过期规则
        expired = [rid for rid, ch in sorted(lang.active_rules.items())
                   if ch.active_to < w.year]
        for rid in expired:
            ch = lang.active_rules.pop(rid)
            w.log("phonology.rule_retire", lang.lang_id,
                  f"音变 {ch.describe()} 窗口结束", payload={"rid": rid})
        rules = sorted(lang.active_rules.values(),
                       key=lambda c: (-c.priority, c.rid))
        for ch in rules:
            if ch.active_from > w.year:
                continue
            self._apply_rule(lang, ch)
        # 形态侵蚀 + 句法耦合
        lost = check_erosion(w, lang)
        if "CASE" in lost and not lang.syntax.fixed_order:
            lang.syntax.fixed_order = True
            w.log("syntax.coupling", lang.lang_id,
                  "格标记脱落 → 语序固定化（形态→句法跨模块耦合）",
                  payload={"lost_categories": lost})

    def _apply_rule(self, lang: LanguageState, ch: SoundChange) -> None:
        w = self.world
        applied = 0
        for lid in sorted(lang.lexemes):
            lex = lang.lexemes[lid]
            if lex.died is not None:
                continue
            wf = lex.current_form()
            if wf is None or not wf.segments:
                continue
            if lex.irregular.get("resist_sound_change") and w.rng.random() < 0.5:
                continue
            if w.rng.random() > ch.prob:
                continue
            new = apply_change_to_form(ch, list(wf.segments), lang.phonemes,
                                       lang.syllable, lang.stress)
            if new is None:
                continue
            old = "".join(wf.segments)
            newtxt = "".join(new)
            if newtxt == old:
                continue
            ev = w.log("phonology.change", lang.lang_id,
                       f"{ch.name}：{old} → {newtxt}"
                       f"（{lang.lexemes[lid].surface()}）",
                       payload={"lid": lid, "from": old, "to": newtxt,
                                "rid": ch.rid},
                       rule=ch.rid)
            update_form(w, lex, new, ev)
            rm = lang.morphemes.get(lex.root_mid)
            if rm is not None:
                rm.form = list(new)
            applied += 1
            if len(lang.innovations) < 400:
                lang.innovations.append(ev.eid)
            ch.applied_count += 1
        # 词缀/助词语素同样受音变影响
        for mid in sorted(lang.morphemes):
            m = lang.morphemes[mid]
            if m.mtype == "root":
                continue
            if not m.form:
                continue
            if w.rng.random() > ch.prob * 0.7:
                continue
            new = apply_change_to_form(ch, list(m.form), lang.phonemes,
                                       lang.syllable, lang.stress)
            if new is None:
                continue
            old = "".join(m.form)
            newtxt = "".join(new)
            if newtxt == old:
                continue
            ev = w.log("phonology.change", lang.lang_id,
                       f"{ch.name}（词缀）：{old} → {newtxt}",
                       payload={"mid": mid, "from": old, "to": newtxt,
                                "rid": ch.rid},
                       rule=ch.rid)
            m.form = list(new)
            ch.applied_count += 1
        if applied:
            w.log("phonology.diffusion", lang.lang_id,
                  f"{ch.name} 本 epoch 扩散到 {applied} 个词形",
                  payload={"rid": ch.rid, "applied": applied}, rule=ch.rid)

    # ---------------------------------------------------------------- 新音变提议
    def proposal_epoch(self, lang: LanguageState) -> None:
        w = self.world
        active = [c for c in lang.active_rules.values() if c.active_to >= w.year]
        if len(active) >= RULE_CAP:
            return
        if w.rng.random() > 0.55 * self.config.change_rate:
            return
        ch = propose_sound_change(w, lang, lang.phonemes, lang.syllable,
                                  self._new_rule_id(lang))
        if ch is None:
            return
        lang.active_rules[ch.rid] = ch
        w.log("phonology.rule_new", lang.lang_id,
              f"新音变产生：{ch.describe()}（{ch.active_from}-{ch.active_to}）",
              payload={"rid": ch.rid, "change": ch.describe()}, rule=ch.rid)

    # ---------------------------------------------------------------- 词汇 epoch
    def lexicon_epoch(self, lang: LanguageState) -> None:
        w = self.world
        cfg = self.config
        cap = int(cfg.lexicon_size * LEX_CAP_FACTOR)
        alive = [l for l in lang.lexemes.values() if l.died is None]
        # 1) 概念覆盖：为无词概念造词根
        covered = {l.concept_id for l in lang.lexemes.values()}
        missing = [cid for cid in sorted(w.concepts) if cid not in covered]
        if missing and len(lang.lexemes) < cap and w.rng.random() < 0.6:
            add_root_lexeme(w, lang, w.concepts[w.rng.choice(missing)])
        # 2) 派生构词
        if alive and len(lang.lexemes) < cap and w.rng.random() < 0.5:
            base = w.rng.choice(sorted(alive, key=lambda x: x.lid))
            cands = [d for d in DERIVATIONS if d["from_pos"] == base.pos]
            if cands:
                derive_word(w, lang, base, self.onto, w.rng.choice(cands))
        # 3) 低频词消亡 + 补位
        if w.rng.random() < 0.18:
            # 功能助词是语法基础设施，不参与随机消亡
            lows = [l for l in alive if l.freq < 0.3 and l.pos != "PART"]
            if lows and len(alive) > cfg.lexicon_size // 2:
                victim = w.rng.choice(sorted(lows, key=lambda x: x.lid))
                kill_word(w, lang, victim, "低频率消亡")
                if w.rng.random() < 0.6:
                    add_root_lexeme(w, lang, w.concepts[victim.concept_id])
        # 4) 同义合并：两词同形 → 记录共时同音
        if w.rng.random() < 0.05:
            forms: dict[str, list[str]] = {}
            for l in sorted(lang.lexemes.values(), key=lambda x: x.lid):
                if l.died is not None:
                    continue
                s = l.surface()
                forms.setdefault(s, []).append(l.lid)
            for s, lids in sorted(forms.items()):
                if len(lids) > 1:
                    w.log("lexicon.homophony", lang.lang_id,
                          f"形式合并/同音：{s} ← {len(lids)} 个词源",
                          payload={"form": s, "lids": lids})
                    break

    # ---------------------------------------------------------------- 语义 epoch
    def semantics_epoch(self, lang: LanguageState) -> None:
        w = self.world
        if w.rng.random() > 0.55 * self.config.sem_rate:
            return
        alive = [l for l in lang.lexemes.values() if l.died is not None or l.died is None]
        alive = [l for l in lang.lexemes.values()]
        cand = sorted((l for l in alive if l.died is None), key=lambda x: x.lid)
        if cand:
            self.sem.shift(lang.lang_id, w.rng.choice(cand).lid)

    # ---------------------------------------------------------------- 形态 epoch
    def morphology_epoch(self, lang: LanguageState) -> None:
        w = self.world
        if w.rng.random() < 0.12:
            grammaticalize(w, lang, self.onto)

    # ---------------------------------------------------------------- 句法 epoch
    def syntax_epoch(self, lang: LanguageState) -> None:
        w = self.world
        syn = lang.syntax
        if w.rng.random() < 0.08 and not syn.fixed_order:
            a, b = w.rng.sample(range(len(syn.order)), 2) if len(syn.order) >= 2 else (0, 0)
            lst = list(syn.order)
            lst[a], lst[b] = lst[b], lst[a]
            old = "".join(syn.order)
            syn.order = tuple(lst)
            w.log("syntax.drift", lang.lang_id,
                  f"基本语序漂移：{old} → {''.join(syn.order)}",
                  payload={"from": old, "to": "".join(syn.order)})
        if w.rng.random() < 0.03:
            syn.question = "invert" if syn.question == "particle" else "particle"
            w.log("syntax.shift", lang.lang_id,
                  f"疑问策略转换 → {syn.question}", payload={"strategy": syn.question})
        if w.rng.random() < 0.03:
            syn.adposition = "post" if syn.adposition == "pre" else "pre"
            w.log("syntax.shift", lang.lang_id,
                  f"附置词类型转换 → {syn.adposition}",
                  payload={"adposition": syn.adposition})

    # ---------------------------------------------------------------- 主循环
    def run(self, years: int, progress: Optional[Callable[[int, int], None]] = None) -> None:
        w = self.world
        step = max(1, years // 25)
        for y in range(years + 1):
            w.year = y
            if y % 40 == 0:
                for lang in self._alive_langs():
                    self.phonology_epoch(lang)
            if y % 700 == 0:
                for lang in self._alive_langs():
                    self.proposal_epoch(lang)
            if y % 10 == 0:
                for lang in self._alive_langs():
                    self.lexicon_epoch(lang)
            if y % 35 == 0:
                for lang in self._alive_langs():
                    self.semantics_epoch(lang)
            if y % 160 == 0:
                for lang in self._alive_langs():
                    self.morphology_epoch(lang)
            if y % 420 == 0:
                for lang in self._alive_langs():
                    self.syntax_epoch(lang)
            if y % 900 == 0:
                if w.rng.random() < 0.3:
                    self.sem.concept_divergence()
                elif w.rng.random() < 0.15:
                    self.sem.concept_merge()
            if self.dialect_engine and y % 60 == 0:
                self.dialect_engine.tick()
            if y % self.config.snapshot_every == 0:
                w.take_snapshot()
            if progress and y % step == 0:
                progress(y, years)
        w.year = years
        w.log("simulation.complete", "-", f"模拟完成：{years} 年",
              payload={"years": years})
        problems = self.history.verify_chain()
        if problems:
            w.log("integrity.error", "-", "；".join(problems[:5]),
                  payload={"problems": problems})
        else:
            w.log("integrity.ok", "-", "历史哈希链校验通过",
                  payload={"events": len(w.events)})
