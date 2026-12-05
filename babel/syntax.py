"""PROJECT BABEL — 句法引擎。

参数化语序（六种基本语序）、名词短语（修饰、领属、格、附置词）、动词短语
（一致关系）、疑问/否定/祈使/复合句/关系从句。生成结果带角色标注，供
语料解析器回读验证。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .core import LanguageState, Lexeme, World
from .morphology import inflect


@dataclass
class Token:
    text: str
    segs: list[str]
    pos: str
    role: str                      # S/O/V/ADJ/GEN/ADP/NEG/Q/COP/REL/CONJ/PREP
    cats: dict[str, str] = field(default_factory=dict)
    lexeme_id: Optional[str] = None
    mid: Optional[str] = None
    gloss: str = ""

    def to_dict(self) -> dict:
        return {"text": self.text, "pos": self.pos, "role": self.role,
                "cats": dict(self.cats), "lexeme_id": self.lexeme_id, "gloss": self.gloss}


def _inflect_or_none(world, lang, lex, cats):
    r = inflect(world, lang, lex, cats)
    return r


def get_particle(world: World, lang: LanguageState, gloss: str) -> Lexeme:
    """获取/创建功能助词（否定、疑问、连接、关系、附置词、系词）。"""
    c = world.concept_by_gloss(gloss)
    if c is None:
        c = world.add_concept(gloss, "function", "function")
    for lex in sorted(lang.lexemes.values(), key=lambda x: x.lid):
        if lex.pos == "PART" and lex.died is None and lex.concept_id == c.cid:
            return lex
    from .lexicon import add_root_lexeme
    return add_root_lexeme(world, lang, c, pos="PART")


# ---------------------------------------------------------------- 选词

def nouns(lang: LanguageState, animacy: Optional[str] = None) -> list[Lexeme]:
    xs = [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
          if l.died is None and l.pos == "NOUN"]
    if animacy:
        xs = [x for x in xs if x.animacy == animacy]
    return xs or [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
                  if l.died is None and l.pos == "NOUN"]


def verbs(lang: LanguageState, tr: Optional[str] = None) -> list[Lexeme]:
    xs = [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
          if l.died is None and l.pos == "VERB"]
    if tr:
        xs = [x for x in xs if x.transitivity == tr]
    return xs or [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
                  if l.died is None and l.pos == "VERB"]


def adjectives(lang: LanguageState) -> list[Lexeme]:
    return [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
            if l.died is None and l.pos == "ADJ"]


# ---------------------------------------------------------------- NP / VP

def make_np(world: World, lang: LanguageState, role: str,
            number: Optional[str] = None, animacy: Optional[str] = None,
            allow_adj: bool = True, allow_case: Optional[str] = None,
            allow_adp: Optional[str] = None) -> list[Token]:
    """构造名词短语，返回 token 列表（含修饰语、格标记、附置词）。"""
    rng = world.rng
    pool = nouns(lang, animacy)
    if not pool:
        return []
    head = rng.choice(pool)
    toks: list[Token] = []
    num = number or ("sg" if rng.random() < 0.75 else "plur")
    cats: dict[str, str] = {}
    if num == "plur":
        cats["NUMBER"] = "PLUR"
    if allow_case:
        cats["CASE"] = allow_case
    if allow_adp:
        p_lex = get_particle(world, lang, allow_adp)
        p_wf = p_lex.current_form()
        p_txt = "".join(p_wf.segments) if p_wf else p_lex.surface()
        if lang.syntax.adposition == "pre":
            toks.append(Token(p_txt, list(p_wf.segments) if p_wf else [], "PART",
                              "ADP", lexeme_id=p_lex.lid, gloss=p_lex.surface()))
    if allow_adj and adjectives(lang) and rng.random() < 0.4:
        adj = rng.choice(adjectives(lang))
        acats = {"DEGREE": "POS"}
        r = _inflect_or_none(world, lang, adj, acats)
        segs, an = r if r else (list(lang.morphemes[adj.root_mid].form), [])
        txt = "".join(segs)
        at = Token(txt, list(segs), "ADJ", "ADJ", cats={"DEGREE": "POS"},
                    lexeme_id=adj.lid, gloss=_gloss_of(world, adj))
        if lang.syntax.adj_noun == "adj-n":
            toks.append(at)
            toks.extend(_noun_tokens(world, lang, head, cats, role))
        else:
            toks.extend(_noun_tokens(world, lang, head, cats, role))
            toks.append(at)
    else:
        toks.extend(_noun_tokens(world, lang, head, cats, role))
    if allow_adp and lang.syntax.adposition == "post":
        p_lex = get_particle(world, lang, allow_adp)
        p_wf = p_lex.current_form()
        p_txt = "".join(p_wf.segments) if p_wf else p_lex.surface()
        toks.append(Token(p_txt, list(p_wf.segments) if p_wf else [], "PART",
                          "ADP", lexeme_id=p_lex.lid, gloss=p_lex.surface()))
    return toks


def _noun_tokens(world, lang, head, cats, role) -> list[Token]:
    r = _inflect_or_none(world, lang, head, cats)
    if r is None:
        wf = head.current_form()
        segs = list(wf.segments) if wf else []
    else:
        segs, _an = r
    txt = "".join(segs)
    return [Token(txt, list(segs), "NOUN", role, cats=dict(cats),
                  lexeme_id=head.lid, gloss=_gloss_of(world, head))]


def _gloss_of(world, lex) -> str:
    c = world.concepts.get(lex.concept_id)
    return c.gloss if c else lex.surface()


def person_of(world, lex) -> str:
    g = _gloss_of(world, lex)
    return {"i": "1", "we": "1", "you": "2"}.get(g, "3")


def make_vp_intrans(world: World, lang: LanguageState, subj_lex: Lexeme,
                    tense: str = "PRES", mood: str = "IND") -> list[Token]:
    rng = world.rng
    pool = verbs(lang, "intr")
    if not pool:
        pool = verbs(lang, None)
    if not pool:
        return []
    v = rng.choice(pool)
    cats = {"TENSE": tense, "MOOD": mood, "PERSON": person_of(world, subj_lex)}
    num = "PLUR" if rng.random() < 0.3 else None
    if num:
        cats["NUMBER"] = num
    r = _inflect_or_none(world, lang, v, cats)
    if r is None:
        wf = v.current_form()
        segs = list(wf.segments) if wf else []
    else:
        segs, _ = r
    return [Token("".join(segs), list(segs), "VERB", "V", cats=dict(cats),
                  lexeme_id=v.lid, gloss=_gloss_of(world, v))]


def make_vp_trans(world: World, lang: LanguageState, subj_lex: Lexeme,
                  obj_lex: Lexeme, tense: str = "PRES",
                  mood: str = "IND") -> list[Token]:
    rng = world.rng
    pool = verbs(lang, "tr")
    if not pool:
        pool = verbs(lang, None)
    if not pool:
        return []
    v = rng.choice(pool)
    cats = {"TENSE": tense, "MOOD": mood, "PERSON": person_of(world, subj_lex)}
    r = _inflect_or_none(world, lang, v, cats)
    if r is None:
        wf = v.current_form()
        segs = list(wf.segments) if wf else []
    else:
        segs, _ = r
    return [Token("".join(segs), list(segs), "VERB", "V", cats=dict(cats),
                  lexeme_id=v.lid, gloss=_gloss_of(world, v))]


def arrange(order: tuple, s: list[Token], o: list[Token], v: list[Token]) -> list[Token]:
    parts = {"S": s, "O": o, "V": v}
    out: list[Token] = []
    for x in order:
        out.extend(parts[x])
    return out


# ---------------------------------------------------------------- 句子

def gen_declarative(world: World, lang: LanguageState) -> list[Token]:
    rng = world.rng
    sp = rng.choice(["intr", "tr", "copula"])
    if sp == "intr":
        subj_pool = nouns(lang)
        if not subj_pool:
            return []
        subj = rng.choice(subj_pool)
        s = make_np(world, lang, "S")
        v = make_vp_intrans(world, lang, subj)
        return arrange(lang.syntax.order, s, [], v)
    if sp == "tr":
        s = make_np(world, lang, "S")
        o = make_np(world, lang, "O", allow_case=rng.choice([None, "ACC"]))
        if not s or not o:
            return []
        subj_lex = _head_lex(world, lang, s)
        obj_lex = _head_lex(world, lang, o)
        v = make_vp_trans(world, lang, subj_lex, obj_lex)
        return arrange(lang.syntax.order, s, o, v)
    # copula
    s = make_np(world, lang, "S")
    preds = adjectives(lang) or nouns(lang)
    if not s or not preds:
        return []
    pred = rng.choice(preds)
    ptoks = _pred_tokens(world, lang, pred)
    cop = None
    if lang.syntax.copula:
        cop_lex = get_particle(world, lang, "be")
        cop = _particle_token(world, lang, cop_lex, "COP")
    v = ([cop] if cop else []) + ptoks
    return arrange(lang.syntax.order, s, [], v)


def _pred_tokens(world, lang, pred) -> list[Token]:
    r = _inflect_or_none(world, lang, pred, {})
    wf = pred.current_form()
    segs = list(r[0]) if r else (list(wf.segments) if wf else [])
    return [Token("".join(segs), list(segs), pred.pos, "PRED",
                  lexeme_id=pred.lid, gloss=_gloss_of(world, pred))]


def _particle_token(world, lang, lex, role) -> Token:
    wf = lex.current_form()
    segs = list(wf.segments) if wf else []
    return Token("".join(segs), list(segs), "PART", role,
                 lexeme_id=lex.lid, gloss=_gloss_of(world, lex))


def _head_lex(world, lang, toks: list[Token]) -> Lexeme:
    for t in toks:
        if t.role in ("S", "O") and t.lexeme_id:
            return lang.lexemes[t.lexeme_id]
    return lang.lexemes[sorted(lang.lexemes)[0]]


def gen_negative(world: World, lang: LanguageState) -> list[Token]:
    base = gen_declarative(world, lang)
    if not base:
        return []
    neg = get_particle(world, lang, "not")
    ntok = _particle_token(world, lang, neg, "NEG")
    vi = next((i for i, t in enumerate(base) if t.role == "V"), None)
    if vi is None:
        return base
    if lang.syntax.negation == "pre":
        base.insert(vi, ntok)
    else:
        base.insert(vi + 1, ntok)
    return base


def gen_interrogative(world: World, lang: LanguageState) -> list[Token]:
    base = gen_declarative(world, lang)
    if not base:
        return []
    if lang.syntax.question == "invert":
        si = next((i for i, t in enumerate(base) if t.role == "S"), None)
        vi = next((i for i, t in enumerate(base) if t.role == "V"), None)
        if si is not None and vi is not None:
            s_tok = base.pop(si)
            vi = next((i for i, t in enumerate(base) if t.role == "V"), 0)
            base.insert(min(vi, len(base)), s_tok)
    q = get_particle(world, lang, "q")
    base.append(_particle_token(world, lang, q, "Q"))
    return base


def gen_wh_question(world: World, lang: LanguageState) -> list[Token]:
    rng = world.rng
    wh = rng.choice(["who", "what"])
    subj_pool = nouns(lang)
    if not subj_pool:
        return []
    obj_lex = rng.choice(nouns(lang))
    o = make_np(world, lang, "O", allow_case="ACC")
    v = make_vp_trans(world, lang, obj_lex, obj_lex)
    wh_lex = get_particle(world, lang, wh)
    wh_tok = _particle_token(world, lang, wh_lex, "S" if wh == "who" else "O")
    if wh == "who":
        return arrange(lang.syntax.order, [wh_tok], o, v)
    return arrange(lang.syntax.order, make_np(world, lang, "S"), [wh_tok], v)


def gen_imperative(world: World, lang: LanguageState) -> list[Token]:
    rng = world.rng
    pool = verbs(lang, "tr") or verbs(lang, None)
    if not pool:
        return []
    v = rng.choice(pool)
    cats = {"TENSE": "PRES", "MOOD": "IMP", "PERSON": "2"}
    r = _inflect_or_none(world, lang, v, cats)
    wf = v.current_form()
    segs = list(r[0]) if r else (list(wf.segments) if wf else [])
    vt = Token("".join(segs), list(segs), "VERB", "V", cats=dict(cats),
               lexeme_id=v.lid, gloss=_gloss_of(world, v))
    o = make_np(world, lang, "O", allow_case="ACC")
    return arrange(lang.syntax.order, [], o, [vt])


def gen_compound(world: World, lang: LanguageState) -> list[Token]:
    a = gen_declarative(world, lang)
    b = gen_declarative(world, lang)
    if not a or not b:
        return a or b
    conj = get_particle(world, lang, "and")
    ct = _particle_token(world, lang, conj, "CONJ")
    return a + [ct] + b


def gen_relative_np(world: World, lang: LanguageState) -> list[Token]:
    """关系从句修饰的名词短语（叙事用）。"""
    head_pool = nouns(lang)
    if not head_pool:
        return []
    head = world.rng.choice(head_pool)
    clause = gen_declarative(world, lang)
    rel = get_particle(world, lang, "rel")
    rt = _particle_token(world, lang, rel, "REL")
    ht = _noun_tokens(world, lang, head, {}, "S")
    if lang.syntax.rel_clause == "post":
        return ht + [rt] + clause
    return [rt] + clause + ht
