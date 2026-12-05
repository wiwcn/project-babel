"""PROJECT BABEL — 方言与谱系引擎。

方言不是预定义的独立语言，而是共同语言在有限接触条件下分化出的历史结果：
* 分化：语言按时间概率分裂为子方言/子语言（深拷贝状态 + 独立演化）。
* 创新传播：音变、借词等创新沿接触网络扩散（接触随谱系距离衰减）。
* 灭绝：小变体随机消亡并记录。
* 谱系树：由 parent_id / born 构建，输出分化时间与共同祖先追溯。
"""
from __future__ import annotations

import copy

from .core import LanguageState, Lexeme, Morpheme, Sense, WordForm, World
from .phonology import propose_sound_change, repair_form


def tree_distance(world: World, a: str, b: str) -> int:
    """谱系树上的世代距离（无关系返回 99）。"""
    la = world.languages.get(a)
    lb = world.languages.get(b)
    if not la or not lb:
        return 99

    def ancestors(x: str):
        out = []
        cur = world.languages.get(x)
        while cur is not None:
            out.append(cur.lang_id)
            if cur.parent_id is None:
                break
            cur = world.languages.get(cur.parent_id)
        return out

    aa, bb = ancestors(a), ancestors(b)
    for i, x in enumerate(aa):
        if x in bb:
            return i + bb.index(x)
    return 99


def common_ancestor(world: World, a: str, b: str) -> str | None:
    la = world.languages.get(a)
    lb = world.languages.get(b)
    if not la or not lb:
        return None

    def ancestors(x: str):
        out = []
        cur = world.languages.get(x)
        while cur is not None:
            out.append(cur.lang_id)
            if cur.parent_id is None:
                break
            cur = world.languages.get(cur.parent_id)
        return out

    aa = ancestors(a)
    for x in ancestors(b):
        if x in aa:
            return x
    return None


class DialectEngine:
    def __init__(self, world: World, config):
        self.world = world
        self.config = config
        self._letter = 0
        self._next_split = 0
        self._next_ext = 0

    def _alive(self) -> list[LanguageState]:
        w = self.world
        return [w.languages[k] for k in sorted(w.languages)
                if w.languages[k].died is None]

    # ---------------------------------------------------------------- 分化
    def split_check(self) -> None:
        w = self.world
        alive = self._alive()
        if len(alive) >= self.config.max_varieties:
            return
        cands = [l for l in alive
                 if l.variety_level == "language" or l.died is None]
        if not cands:
            return
        parent = w.rng.choice(sorted(cands, key=lambda x: x.lang_id))
        p_split = min(0.6, max(0.05, (w.year - parent.born) / 25000.0))
        if w.rng.random() > p_split * 0.25:
            return
        child = copy.deepcopy(parent)
        self._letter += 1
        child.lang_id = w.nid("lang")
        child.name = f"{parent.name}-{chr(ord('a') + self._letter)}"
        child.parent_id = parent.lang_id
        child.variety_level = "dialect"
        child.born = w.year
        child.died = None
        child.innovations = []
        w.languages[child.lang_id] = child
        w.variety_parent[child.lang_id] = parent.lang_id
        # 子语言立即携带一条自己的创新音变（区别性创新）
        ch = propose_sound_change(w, child, child.phonemes, child.syllable,
                                  w.nid("rule"))
        if ch is not None:
            child.active_rules[ch.rid] = ch
            child.innovations.append(ch.rid)
        ev = w.log("dialect.split", child.lang_id,
                   f"方言分化：{parent.name} → {child.name}"
                   f"（共同祖先追溯自 {parent.lang_id}）",
                   payload={"parent": parent.lang_id, "child": child.lang_id})
        parent.innovations.append(ev.eid)

    # ---------------------------------------------------------------- 传播
    def diffuse(self) -> None:
        """创新沿谱系接触网络水平扩散：借词 + 特征传递。"""
        w = self.world
        alive = self._alive()
        if len(alive) < 2:
            return
        src = w.rng.choice(sorted(alive, key=lambda x: x.lang_id))
        tgt = w.rng.choice(sorted(alive, key=lambda x: x.lang_id))
        if src.lang_id == tgt.lang_id:
            return
        d = tree_distance(w, src.lang_id, tgt.lang_id)
        contact = self.config.contact_base / (1 + d)
        if w.rng.random() > contact * 0.35:
            return
        pool = [l for l in sorted(src.lexemes.values(), key=lambda x: x.lid)
                if l.died is None and l.source_lang is None]
        if not pool:
            return
        loan_src = w.rng.choice(pool)
        wf = loan_src.current_form()
        if wf is None or not wf.segments:
            return
        segs = repair_form(list(wf.segments), tgt.phonemes, tgt.syllable)
        if segs is None:
            return
        # 借词在目标语言中建立自己的词根语素（不可直接引用源语言语素）
        rmid = w.nid("m")
        tgt.morphemes[rmid] = Morpheme(
            mid=rmid, form=list(segs), gloss=f"loan:{loan_src.lid}",
            mtype="root", pos=loan_src.pos, cats={}, born=w.year,
            etymon=f"loan:{loan_src.etymon or loan_src.root_mid}")
        lid = w.nid("l")
        lex = Lexeme(
            lid=lid, lang=tgt.lang_id, pos=loan_src.pos,
            root_mid=rmid, concept_id=loan_src.concept_id,
            senses=[Sense(concept_id=loan_src.concept_id, year_from=w.year)],
            forms=[WordForm(fid=w.nid("wf"), segments=list(segs),
                            year_from=w.year, year_to=None,
                            origin="loan")],
            transitivity=loan_src.transitivity, animacy=loan_src.animacy,
            born=w.year, etymon=f"loan:{loan_src.etymon}",
            source_lang=src.lang_id, freq=round(loan_src.freq * 0.4, 4))
        tgt.lexemes[lid] = lex
        w.log("dialect.borrowing", tgt.lang_id,
              f"借用：{loan_src.surface()}（来自 {src.name}）"
              f" → {''.join(segs)}（谱系距离 {d}，接触度 {contact:.2f}）",
              payload={"from_lang": src.lang_id, "to_lid": lid,
                       "source_lid": loan_src.lid, "dist": d})

    # ---------------------------------------------------------------- 灭绝
    def extinction_check(self) -> None:
        w = self.world
        alive = self._alive()
        if len(alive) <= 2 or w.rng.random() > 0.08:
            return
        small = min(alive, key=lambda l: len(l.lexemes))
        small.died = w.year
        w.log("dialect.extinction", small.lang_id,
              f"{small.name} 灭绝（{w.year} 年，词汇量 {len(small.lexemes)}）",
              payload={"died": w.year})

    # ---------------------------------------------------------------- tick
    def tick(self) -> None:
        w = self.world
        if not self.config.dialect_enabled or len(self._alive()) < 1:
            return
        self.diffuse()
        # 以自身计数器调度（tick 调用周期与目标周期可能不同）
        if w.year >= self._next_split:
            self.split_check()
            self._next_split = w.year + 500
        if w.year >= self._next_ext:
            self.extinction_check()
            self._next_ext = w.year + 900


# ---------------------------------------------------------------- 谱系报告

def phylogeny(world: World) -> list[dict]:
    rows = []
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        anc = None
        if lg.parent_id:
            p = world.languages.get(lg.parent_id)
            anc = p.name if p else None
        rows.append({
            "lang_id": lid, "name": lg.name,
            "level": lg.variety_level,
            "parent": lg.parent_id, "ancestor_name": anc,
            "born": lg.born, "died": lg.died,
            "innovations": len(lg.innovations),
        })
    return rows
