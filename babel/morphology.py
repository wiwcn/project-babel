"""PROJECT BABEL — 形态引擎。

支持孤立/黏着/融合/多式综合四种形态类型的参数化表达；词缀法、融合（组合范畴
单一词缀）、语法化（实词→词缀）、不规则形式、以及形态侵蚀检测（与音变联动）。
"""
from __future__ import annotations

from typing import Optional

from .core import LanguageState, Lexeme, Morpheme, MorphSpec, World
from .phonology import gen_syllable, is_legal_form, repair_form

CATEGORIES = {
    "NOUN": ["NUMBER", "CASE"],
    "VERB": ["TENSE", "ASPECT", "MOOD", "PERSON"],
    "ADJ": ["DEGREE"],
}
VALUES = {
    ("NOUN", "NUMBER"): ["SG", "PLUR"],
    ("NOUN", "CASE"): ["NOM", "ACC", "GEN", "DAT", "LOC"],
    ("VERB", "TENSE"): ["PRES", "PAST", "FUT"],
    ("VERB", "ASPECT"): ["IMPFV", "PFV"],
    ("VERB", "MOOD"): ["IND", "IMP", "SUBJ"],
    ("VERB", "PERSON"): ["1", "2", "3"],
    ("ADJ", "DEGREE"): ["POS", "COMP", "SUP"],
}
SLOT_ORDER = {"NOUN": ["NUMBER", "CASE"], "VERB": ["TENSE", "ASPECT", "MOOD", "PERSON"],
              "ADJ": ["DEGREE"]}

# 语法化来源：实义动词 → 词缀，标注目标范畴
GRAMMATICALIZATION = [
    ("go", "VERB", "TENSE", "FUT", "将行→将来时"),
    ("want", "VERB", "MOOD", "DES", "意愿→祈愿式"),
    ("finish", "VERB", "ASPECT", "PFV", "完成→完成体"),
    ("say", "VERB", "MOOD", "QUOT", "言说→引语式"),
    ("can", "VERB", "MOOD", "POT", "能力→潜能式"),
]


def _affix_key(pos: str, cat: str, val: str) -> str:
    return f"{pos}|{cat}={val}"


def build_morphology(world: World, lang: LanguageState, cfg, spec_affixes=None) -> MorphSpec:
    mtype = (cfg.morph_type or "agglutinative").lower()
    order = (cfg.morph_order or "suffix").lower()
    morph = MorphSpec(mtype=mtype, order=order,
                      slot_order={k: list(v) for k, v in SLOT_ORDER.items()})

    def new_affix(gloss, cats, mtype_=None) -> str:
        form = gen_syllable(world.rng, lang.phonemes, lang.syllable, nsyl=1)
        mid = world.nid("m")
        lang.morphemes[mid] = Morpheme(
            mid=mid, form=list(form), gloss=gloss,
            mtype=(mtype_ or ("particle" if mtype == "isolating" else
                              ("prefix" if order == "prefix" else "suffix"))),
            pos=None, cats=dict(cats), born=world.year)
        return mid

    # DSL 提供的词缀优先
    provided = {}
    for a in (spec_affixes or []):
        key = _affix_key(a["pos"].upper(), a["cat"], a["val"])
        segs = [c for c in a["form"] if c in lang.phonemes]
        if not segs:
            continue
        mid = world.nid("m")
        lang.morphemes[mid] = Morpheme(mid=mid, form=segs, gloss=a["form"],
                                       mtype="prefix" if order == "prefix" else "suffix",
                                       pos=a["pos"].upper(),
                                       cats={a["cat"]: a["val"]}, born=world.year)
        provided[key] = mid

    skip = {("VERB", "PERSON")} if mtype == "polysynthetic" else set()
    for pos, cats in CATEGORIES.items():
        for cat in cats:
            if (pos, cat) in skip:
                continue
            for val in VALUES[(pos, cat)]:
                if val in ("SG", "NOM", "PRES", "IND", "IMPFV", "POS"):
                    continue  # 零形式/默认值不生成词缀
                key = _affix_key(pos, cat, val)
                if key in provided:
                    morph.affixes[key] = provided[key]
                    continue
                mid = new_affix(f"{cat.lower()}.{val.lower()}", {cat: val})
                morph.affixes[key] = mid
    if mtype == "fusional":
        morph.fusion = 0.7
    elif mtype == "agglutinative":
        morph.fusion = 0.15
    world.log("morphology.build", lang.lang_id,
              f"形态系统建立：{mtype} / {order}，词缀 {len(morph.affixes)} 个",
              payload={"type": mtype, "affixes": len(morph.affixes)})
    return morph


def get_cat_values(cats: dict) -> dict:
    return {k: v for k, v in cats.items()}


def inflect(world: World, lang: LanguageState, lexeme: Lexeme,
            cats: dict) -> Optional[tuple[list[str], list[dict]]]:
    """按范畴集返回（表层形式, 分析列表）。非法时 None。"""
    morph = lang.morph
    stem_m = lang.morphemes.get(lexeme.root_mid)
    if stem_m is None:
        return None
    base = list(stem_m.form)
    if not base:
        return None
    if not cats:
        return base, []
    pos = lexeme.pos
    analyses: list[dict] = []

    if morph.mtype == "fusional":
        mid = _fusional_lookup(morph, pos, cats)
        if mid is None:
            mid = ensure_fusional_combo(world, lang, pos, cats)
        m = lang.morphemes[mid]
        if morph.order == "prefix":
            segs = list(m.form) + list(base)
        else:
            segs = list(base) + list(m.form)
        rep = _repair(world, lang, segs)
        if rep is None:
            return None
        analyses.append({"cat": "+".join(sorted(cats)), "mid": mid,
                         "value": ".".join(f"{k}={v}" for k, v in sorted(cats.items()))})
        return rep, analyses

    # 孤立语：插入独立助词（仍作为语素，分析标 analytic）
    # 黏着/多式综合：按槽位附加
    affixes = []
    for cat in SLOT_ORDER.get(pos, []):
        if cat in cats:
            key = _affix_key(pos, cat, cats[cat])
            mid = morph.affixes.get(key)
            if mid:
                affixes.append((key, mid))
    parts = [base]
    for key, mid in affixes:
        m = lang.morphemes.get(mid)
        if m is None:
            continue
        parts.append(list(m.form))
        analyses.append({"cat": key.split("|")[1].split("=")[0], "mid": mid,
                         "analytic": morph.mtype == "isolating"})
    segs: list[str] = []
    if morph.order == "prefix":
        for p in reversed(parts[1:]):
            segs.extend(p)
        segs.extend(base)
    else:
        for p in parts:
            segs.extend(p)
    rep = _repair(world, lang, segs)
    if rep is None:
        return None
    return rep, analyses


def _fusional_lookup(morph: MorphSpec, pos: str, cats: dict) -> Optional[str]:
    """融合型：优先整组范畴单一词缀，回退逐范畴。"""
    if not cats:
        return None
    combo_key = f"{pos}|" + "|".join(f"{k}={v}" for k, v in sorted(cats.items()))
    if combo_key in morph.affixes:
        return morph.affixes[combo_key]
    # 逐范畴（融合度不足时的降级）
    for cat in SLOT_ORDER.get(pos, []):
        if cat in cats:
            key = _affix_key(pos, cat, cats[cat])
            if key in morph.affixes:
                return morph.affixes[key]
    return None


def _repair(world, lang, segs):
    from .phonology import repair_form
    s = [x for x in segs if isinstance(x, str)]
    return repair_form(s, lang.phonemes, lang.syllable)


def ensure_fusional_combo(world: World, lang: LanguageState, pos: str, cats: dict) -> str:
    """融合型按需创建组合词缀（保证每次使用形式一致）。"""
    morph = lang.morph
    combo_key = f"{pos}|" + "|".join(f"{k}={v}" for k, v in sorted(cats.items()))
    if combo_key in morph.affixes:
        return morph.affixes[combo_key]
    base_key = _affix_key(pos, sorted(cats)[0], cats[sorted(cats)[0]])
    src = morph.affixes.get(base_key)
    form = list(lang.morphemes[src].form) if src else \
        gen_syllable(world.rng, lang.phonemes, lang.syllable, nsyl=1)
    mid = world.nid("m")
    lang.morphemes[mid] = Morpheme(mid=mid, form=list(form),
                                   gloss=".".join(f"{k}{v}" for k, v in sorted(cats.items())),
                                   mtype="prefix" if morph.order == "prefix" else "suffix",
                                   pos=pos, cats=dict(cats), born=world.year)
    morph.affixes[combo_key] = mid
    return mid


def check_erosion(world: World, lang: LanguageState) -> list[str]:
    """词缀被音变侵蚀为空/非法 → 范畴消失（与句法耦合由演化引擎处理）。"""
    lost = []
    for key in sorted(lang.morph.affixes):
        mid = lang.morph.affixes[key]
        m = lang.morphemes.get(mid)
        if m is None or not m.form or not is_legal_form(m.form, lang.phonemes, lang.syllable):
            del lang.morph.affixes[key]
            cat = key.split("|")[1].split("=")[0]
            lost.append(cat)
            world.log("morphology.erosion", lang.lang_id,
                      f"语法范畴 {cat} 的词缀 {key} 因语音侵蚀而消失",
                      payload={"key": key, "mid": mid})
    return lost


def grammaticalize(world: World, lang: LanguageState, onto=None) -> Optional[str]:
    """实词虚化：内容动词 → 附着语素/词缀（语法化）。"""
    for gloss, pos, cat, val, desc in GRAMMATICALIZATION:
        cands = [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
                 if l.died is None and l.pos == pos and
                 world.concepts[l.concept_id].gloss == gloss]
        if not cands:
            continue
        src = cands[0]
        src_wf = src.current_form()
        if src_wf is None or not src_wf.segments:
            continue
        # 截取首音节长度的形式作为词缀，并修复到目标语音系
        form = list(src_wf.segments[:max(2, len(src_wf.segments) // 2)])
        rep = repair_form(form, lang.phonemes, lang.syllable)
        if rep is None:
            rep = gen_syllable(world.rng, lang.phonemes, lang.syllable, nsyl=1)
        form = list(rep)
        mid = world.nid("m")
        lang.morphemes[mid] = Morpheme(mid=mid, form=form, gloss=f"gram:{cat}={val}",
                                       mtype="clitic", pos=pos,
                                       cats={cat: val}, born=world.year,
                                       etymon=src.etymon)
        lang.morph.affixes[_affix_key(pos, cat, val)] = mid
        src.register = "grammaticalized"
        ev = world.log("morphology.grammaticalization", lang.lang_id,
                       f"语法化：{world.concepts[src.concept_id].gloss}"
                       f"（{src.surface()}）→ {cat}={val} 词缀 {''.join(form)}（{desc}）",
                       payload={"from_lid": src.lid, "mid": mid,
                                "cat": cat, "val": val, "desc": desc},
                       rule="grammaticalization")
        return cat
    return None


def mark_irregulars(world: World, lang: LanguageState, rate: float = 0.06) -> None:
    """高频词成为不规则形式载体（抗拒某些音变，有事件记录）。"""
    alive = [l for l in lang.lexemes.values() if l.died is None]
    alive.sort(key=lambda x: -x.freq)
    n = max(1, int(len(alive) * rate))
    for lex in alive[:n]:
        if not lex.irregular:
            lex.irregular["resist_sound_change"] = True
            world.log("morphology.irregular", lang.lang_id,
                      f"高频词 {lex.surface()}（{world.concepts[lex.concept_id].gloss}）"
                      f"成为不规则形式",
                      payload={"lid": lex.lid})
