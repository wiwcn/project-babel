"""PROJECT BABEL — 语料与文献引擎。

程序化句子生成器（陈述/疑问/否定/祈使/复合/对话/叙事/法律/诗歌/编年记录）
+ 自研解析器：生成的文本必须能被自身解析并通过语法检查（回读验证）。
所有文本按所处时代的语言状态生成，方言分别生成。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .core import LanguageState, World
from .phonology import syllabify
from .syntax import (Token, gen_compound, gen_declarative, gen_imperative,
                     gen_interrogative, gen_negative, gen_relative_np,
                     gen_wh_question, get_particle, nouns, verbs)


@dataclass
class Utterance:
    kind: str
    lang_id: str
    year: int
    tokens: list[Token]
    note: str = ""

    @property
    def text(self) -> str:
        return " ".join(t.text for t in self.tokens if t.text)

    @property
    def gloss(self) -> str:
        return " ".join(f"{t.role}:{t.gloss}" + (f".{'.'.join(f'{k}{v}' for k, v in sorted(t.cats.items()))}"
                         if t.cats else "") for t in self.tokens if t.text)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "lang_id": self.lang_id, "year": self.year,
                "text": self.text, "gloss": self.gloss,
                "tokens": [t.to_dict() for t in self.tokens]}


# ---------------------------------------------------------------- 生成

def gen_sentence(world: World, lang: LanguageState, kind: str) -> Optional[Utterance]:
    if kind == "declarative":
        toks = gen_declarative(world, lang)
    elif kind == "interrogative":
        toks = gen_interrogative(world, lang)
    elif kind == "negative":
        toks = gen_negative(world, lang)
    elif kind == "imperative":
        toks = gen_imperative(world, lang)
    elif kind == "wh_question":
        toks = gen_wh_question(world, lang)
    elif kind == "compound":
        toks = gen_compound(world, lang)
    else:
        toks = gen_declarative(world, lang)
    if not toks:
        return None
    return Utterance(kind=kind, lang_id=lang.lang_id, year=world.year, tokens=toks)


def gen_narrative(world: World, lang: LanguageState, n: int = 4) -> Optional[Utterance]:
    parts: list[Token] = []
    for _ in range(n):
        r = world.rng.random()
        if r < 0.25:
            rel = gen_relative_np(world, lang)
            parts.extend(rel)
            conj = get_particle(world, lang, "and")
            wf = conj.current_form()
            from .syntax import _particle_token
            parts.append(_particle_token(world, lang, conj, "CONJ"))
        elif r < 0.6:
            parts.extend(gen_compound(world, lang))
        else:
            parts.extend(gen_declarative(world, lang))
    if not parts:
        return None
    return Utterance(kind="narrative", lang_id=lang.lang_id, year=world.year,
                     tokens=parts)


def gen_dialogue(world: World, lang: LanguageState, turns: int = 4) -> list[Utterance]:
    out = []
    for i in range(turns):
        kind = "imperative" if i % 2 == 0 else "interrogative"
        u = gen_sentence(world, lang, kind)
        if u:
            out.append(u)
    return out


def gen_law(world: World, lang: LanguageState, clauses: int = 5) -> Utterance:
    if_ = get_particle(world, lang, "if")
    then = get_particle(world, lang, "then")
    from .syntax import _particle_token
    toks: list[Token] = []
    for i in range(clauses):
        if i:
            toks.extend(gen_declarative(world, lang))
            continue
        toks.extend([_particle_token(world, lang, if_, "COND")])
        toks.extend(gen_declarative(world, lang))
        toks.extend([_particle_token(world, lang, then, "CONS")])
        toks.extend(gen_declarative(world, lang))
    return Utterance(kind="law", lang_id=lang.lang_id, year=world.year, tokens=toks)


def _count_syllables(world, lang, segs) -> int:
    s = syllabify(list(segs), lang.phonemes, lang.syllable)
    return len(s) if s else 0


def gen_poetry(world: World, lang: LanguageState, lines: int = 4,
               syll_per_line: int = 6) -> Utterance:
    """按音节数选词的程式化诗歌；偶数行尝试押尾韵。"""
    pool = [l for l in sorted(lang.lexemes.values(), key=lambda x: x.lid)
            if l.died is None and l.pos in ("NOUN", "VERB", "ADJ")]
    by_syll: dict[int, list] = {}
    for l in pool:
        wf = l.current_form()
        if not wf:
            continue
        n = _count_syllables(world, lang, wf.segments)
        if 1 <= n <= 4:
            by_syll.setdefault(n, []).append(l)
    toks: list[Token] = []
    rhyme_seg = None
    for li in range(lines):
        remain = syll_per_line
        first = True
        while remain > 0:
            cands = [n for n in by_syll if n <= remain]
            if not cands:
                break
            n = world.rng.choice(sorted(cands))
            word = world.rng.choice(by_syll[n])
            if li % 2 == 1 and rhyme_seg is not None and remain == n:
                rh = [w for w in by_syll[n]
                      if w.current_form() and w.current_form().segments[-1] == rhyme_seg]
                if rh:
                    word = world.rng.choice(rh)
            wf = word.current_form()
            segs = list(wf.segments)
            toks.append(Token("".join(segs), segs, word.pos, "POET",
                              cats={}, lexeme_id=word.lid,
                              gloss=(word.surface())))
            remain -= n
            first = False
        if toks and li % 2 == 1:
            # 记住奇数行末音段供下一偶数行押韵
            pass
        if toks and li % 2 == 0:
            last_word_tok = toks[-1]
            rhyme_seg = last_word_tok.segs[-1] if last_word_tok.segs else None
        if li != lines - 1:
            toks.append(Token(".", ["."], "PUNCT", "LINEBREAK"))
    return Utterance(kind="poetry", lang_id=lang.lang_id, year=world.year, tokens=toks)


def gen_record(world: World, lang: LanguageState) -> Utterance:
    """编年记录体：数字 + 事件句。"""
    num_pool = [l for l in lang.lexemes.values()
                if l.pos == "NUM" and l.died is None]
    toks: list[Token] = []
    if num_pool:
        num = world.rng.choice(sorted(num_pool, key=lambda x: x.lid))
        wf = num.current_form()
        segs = list(wf.segments) if wf else []
        toks.append(Token("".join(segs), segs, "NUM", "TIME",
                          lexeme_id=num.lid, gloss=num.surface()))
    toks.extend(gen_declarative(world, lang))
    return Utterance(kind="record", lang_id=lang.lang_id, year=world.year, tokens=toks)


# ---------------------------------------------------------------- 解析器

def _concept_gloss(world: World, lex) -> str:
    c = world.concepts.get(lex.concept_id)
    return c.gloss if c else ""


def _segment_forms(lang: LanguageState, lex, text: str,
                   year: Optional[int]) -> list[dict]:
    """词干+词缀切分的全部范畴组合（融合/歧义语素会产生多个）。"""
    wf = lex.current_form(year)
    if wf is None:
        return []
    stem = "".join(wf.segments)
    if not stem or len(stem) == len(text):
        return []
    slots = lang.morph.slot_order.get(lex.pos, [])
    if lang.morph.order == "prefix":
        if not text.endswith(stem):
            return []
        rest = text[:len(text) - len(stem)]

        def consumable(r: str, af: str) -> bool:
            return r.endswith(af)

        def strip(r: str, af: str) -> str:
            return r[:len(r) - len(af)]
    else:
        if not text.startswith(stem):
            return []
        rest = text[len(stem):]

        def consumable(r: str, af: str) -> bool:
            return r.startswith(af)

        def strip(r: str, af: str) -> str:
            return r[len(af):]

    # 每个槽位既允许「附加对应词缀」，也允许「整类缺省/零形式」；
    # 同一音串可能同时满足多个槽位（如 ASPECT 'o' 与 MOOD 'o'），
    # 因此必须枚举全部组合，交由句法层消歧。
    seq = list(slots)
    memo: dict[tuple[int, str], list[dict]] = {}

    def rec(i: int, r: str) -> list[dict]:
        key = (i, r)
        if key in memo:
            return memo[key]
        res: list[dict] = []
        if i == len(seq):
            if r == "":
                res.append({})
        else:
            cat = seq[i]
            # 分支一：该范畴以零形式出现，不消耗音串
            res.extend(rec(i + 1, r))
            # 分支二：在该位置匹配一个词缀（遍历所有同槽候选）
            for key2 in sorted(lang.morph.affixes):
                pos, kv = key2.split("|", 1)
                if pos != lex.pos or not kv.startswith(cat + "="):
                    continue
                m = lang.morphemes.get(lang.morph.affixes[key2])
                if m is None or not m.form:
                    continue
                af = "".join(m.form)
                if consumable(r, af):
                    val = kv.split("=", 1)[1]
                    for tail in rec(i + 1, strip(r, af)):
                        d = dict(tail)
                        d[cat] = val
                        res.append(d)
        uniq: dict[tuple, dict] = {}
        for d in res:
            uniq.setdefault(tuple(sorted(d.items())), d)
        memo[key] = list(uniq.values())
        return memo[key]

    return [d for d in rec(0, rest) if d]


def analyze_token_all(world: World, lang: LanguageState, text: str,
                      year: Optional[int] = None) -> list[dict]:
    """一个语符的全部候选分析（整词匹配 + 词干词缀切分）。"""
    out: list[dict] = []
    seen: set = set()

    def add(lid: str, cats: dict, exact: bool, stem_len: int) -> None:
        key = (lid, tuple(sorted(cats.items())), exact)
        if key in seen:
            return
        seen.add(key)
        lex = lang.lexemes[lid]
        out.append({"lexeme_id": lid, "pos": lex.pos, "cats": dict(cats),
                    "exact": exact, "gloss": _concept_gloss(world, lex),
                    "_stem": stem_len})

    # 1) 直接形式匹配（同形异词会产生多个候选）
    for lid in sorted(lang.lexemes):
        lex = lang.lexemes[lid]
        if lex.died is not None:
            continue
        for wf in lex.forms:
            if year is not None:
                if wf.year_from > year or (wf.year_to is not None and year >= wf.year_to):
                    continue
            if "".join(wf.segments) == text:
                add(lid, {}, True, len(text))
    # 2) 词干 + 词缀切分（全部范畴组合）
    for lid in sorted(lang.lexemes):
        lex = lang.lexemes[lid]
        if lex.died is not None or lex.pos not in lang.morph.slot_order:
            continue
        wf = lex.current_form(year)
        if wf is None:
            continue
        stem = "".join(wf.segments)
        for cats in _segment_forms(lang, lex, text, year):
            add(lid, cats, False, len(stem))
    out.sort(key=lambda d: (not d["exact"], -d["_stem"], len(d["cats"]),
                            d["lexeme_id"]))
    for d in out:
        d.pop("_stem")
    return out


def analyze_token(world: World, lang: LanguageState, text: str,
                  year: Optional[int] = None) -> Optional[dict]:
    """最优单一分析（供简单调用方使用）。"""
    all_ = analyze_token_all(world, lang, text, year)
    return all_[0] if all_ else None


_CONNECTOR_GLOSSES = {"and", "if", "then", "rel"}


def _check_clause(core: list[Token]) -> tuple[bool, str]:
    core = [t for t in core if t.pos not in ("PART", "PUNCT", "NUM")]
    vs = [t for t in core if t.pos == "VERB"]
    nouns = [t for t in core if t.pos in ("NOUN", "PRON")]
    adjs = [t for t in core if t.pos == "ADJ"]
    if len(vs) == 1:
        if len(nouns) > 2:
            return False, f"名词性论元 {len(nouns)}>2"
        if len(adjs) > 2:
            return False, "形容词修饰语多于两个"
        # 格标记一致性：宾格/与格/方位格不得同时出现在两个名词上（过度标记）
        acc = [t for t in nouns if t.cats.get("CASE") in ("ACC", "DAT", "LOC")]
        if len(acc) > 1:
            return False, "多个带宾格/与格/方位格的名词"
        return True, "ok"
    if len(vs) == 0:
        # 系词句（系词为助词或零系词）：S + 修饰语 + PRED
        if len(nouns) > 2 or len(adjs) > 2:
            return False, f"无动词句成分异常（名 {len(nouns)} 形 {len(adjs)}）"
        return True, "ok"
    return False, f"子句动词数 {len(vs)}≠1"


def check_pattern(tokens: list[Token]) -> tuple[bool, str]:
    """结构识别（顺序无关）：按连接词切分子句后逐句校验。"""
    segs: list[list[Token]] = []
    cur: list[Token] = []
    for t in tokens:
        if t.pos == "PART" and t.gloss.lower() in _CONNECTOR_GLOSSES:
            segs.append(cur)
            cur = []
        else:
            cur.append(t)
    segs.append(cur)
    for seg in segs:
        ok, why = _check_clause(seg)
        if not ok:
            return False, why
    return True, "ok"


def check_agreement(tokens: list[Token]) -> tuple[bool, str]:
    verb = next((t for t in tokens if t.pos == "VERB"), None)
    if verb is not None and verb.cats.get("MOOD") == "IMP":
        # 祈使句无显式主语，人称一致不适用
        return True, "ok"
    nouns = [t for t in tokens if t.pos in ("NOUN", "PRON")]
    # 主语 = 无受格标记、位于动词前（若无则取第一个）的名词性成分
    vi = next((i for i, t in enumerate(tokens) if t.pos == "VERB"), 0)
    pre = [t for t in tokens[:vi] if t.pos in ("NOUN", "PRON")]
    subj = None
    for t in pre:
        if t.cats.get("CASE") not in ("ACC", "DAT", "GEN", "LOC"):
            subj = t
            break
    if subj is None and pre:
        subj = pre[0]
    if subj is None and nouns:
        subj = nouns[0]
    if subj and verb:
        if "NUMBER" in verb.cats and "NUMBER" in subj.cats:
            if verb.cats["NUMBER"] != subj.cats["NUMBER"]:
                return False, "数不一致"
        if "PERSON" in verb.cats:
            expect = {"i": "1", "we": "1", "you": "2"}.get(subj.gloss.lower(), "3")
            if verb.cats["PERSON"] != expect:
                return False, f"人称不一致 {verb.cats['PERSON']}≠{expect}"
    return True, "ok"


def _tokens_of(raw: list[str], analyses: list[dict]) -> list[Token]:
    return [Token(r, [], a["pos"], "X", cats=a["cats"],
                  lexeme_id=a["lexeme_id"], gloss=a.get("gloss", ""))
            for r, a in zip(raw, analyses)]


def _grammar_ok(toks: list[Token]) -> tuple[bool, str]:
    ok1, why1 = check_pattern(toks)
    ok2, why2 = check_agreement(toks)
    return (ok1 and ok2), ("" if ok1 and ok2 else f"{why1};{why2}")


def parse_text(world: World, lang: LanguageState, text: str,
               year: Optional[int] = None) -> dict:
    raw = [t for t in text.replace(".", " ").split() if t]
    if not raw:
        return {"ok": False, "reason": "空文本"}
    options: list[list[dict]] = []
    for r in raw:
        opts = analyze_token_all(world, lang, r, year)
        if not opts:
            return {"ok": False, "reason": f"无法分析语符 {r!r}"}
        options.append(opts)
    best = [o[0] for o in options]
    ok, why = _grammar_ok(_tokens_of(raw, best))
    if ok:
        return {"ok": True, "pattern": "ok", "agreement": "ok",
                "analyses": [{"token": r, **a} for r, a in zip(raw, best)],
                "reason": ""}
    # 同形歧义：按子句约束剪枝的回溯搜索，寻找满足语法的一种分析组合
    chosen = _disambiguate(raw, options)
    if chosen is not None:
        return {"ok": True, "pattern": "ok", "agreement": "ok",
                "analyses": [{"token": r, **a} for r, a in zip(raw, chosen)],
                "reason": ""}
    return {"ok": False, "pattern": why, "agreement": "",
            "analyses": [{"token": r, **a} for r, a in zip(raw, best)],
            "reason": why}


def _counts_add(counts: dict, a: dict) -> bool:
    """把一个语符计入子句统计；超出合法上限返回 False（剪枝）。"""
    c = dict(counts)
    if a["pos"] == "VERB":
        c["v"] += 1
    elif a["pos"] in ("NOUN", "PRON"):
        c["n"] += 1
        if a["cats"].get("CASE") in ("ACC", "DAT", "LOC"):
            c["acc"] += 1
    elif a["pos"] == "ADJ":
        c["a"] += 1
    return not (c["v"] > 1 or c["n"] > 2 or c["a"] > 2 or c["acc"] > 1)


def _disambiguate(raw: list[str], options: list[list[dict]]) -> Optional[list[dict]]:
    """回溯搜索满足句法检查的分析组合；无解返回 None。"""
    n = len(options)

    def dfs(i: int, assigns: list[dict], counts: dict) -> Optional[list[dict]]:
        if i == n:
            return list(assigns) if _grammar_ok(_tokens_of(raw, assigns))[0] else None
        for a in options[i]:
            if a["pos"] == "PART" and a.get("gloss", "").lower() in _CONNECTOR_GLOSSES:
                nxt = {"v": 0, "n": 0, "a": 0, "acc": 0}   # 连接词切分新子句
            elif a["pos"] in ("PART", "PUNCT", "NUM"):
                nxt = counts
            else:
                if not _counts_add(counts, a):
                    continue
                nxt = {k: counts[k] for k in counts}
                if a["pos"] == "VERB":
                    nxt["v"] += 1
                elif a["pos"] in ("NOUN", "PRON"):
                    nxt["n"] += 1
                    if a["cats"].get("CASE") in ("ACC", "DAT", "LOC"):
                        nxt["acc"] += 1
                elif a["pos"] == "ADJ":
                    nxt["a"] += 1
            assigns.append(a)
            r = dfs(i + 1, assigns, nxt)
            if r is not None:
                return r
            assigns.pop()
        return None

    return dfs(0, [], {"v": 0, "n": 0, "a": 0, "acc": 0})


def roundtrip_check(world: World, lang: LanguageState, n: int = 100,
                    seed_offset: int = 0) -> dict:
    """生成→解析回读验证。返回统计。"""
    from .core import World as _W  # noqa
    rng_state = world.rng.getstate()
    world.rng.seed(world.seed + 991 + seed_offset)
    kinds = ["declarative", "interrogative", "negative", "imperative",
             "wh_question", "compound"]
    ok, fail = 0, 0
    reasons: dict[str, int] = {}
    samples = []
    for i in range(n):
        kind = kinds[i % len(kinds)]
        u = gen_sentence(world, lang, kind)
        if u is None:
            continue
        res = parse_text(world, lang, u.text)
        if res["ok"]:
            ok += 1
            if len(samples) < 3:
                samples.append(u)
        else:
            fail += 1
            r = res.get("reason", "?")
            reasons[r] = reasons.get(r, 0) + 1
    world.rng.setstate(rng_state)
    return {"ok": ok, "fail": fail, "reasons": reasons, "samples": samples}


def generate_corpus(world: World, lang: LanguageState,
                    years_total: int) -> dict[str, list[Utterance]]:
    """按时代（原始/古代/中期/现代）采样语料。"""
    eras = {"proto": 0, "ancient": int(years_total * 0.25),
            "middle": int(years_total * 0.55), "modern": int(years_total * 0.9)}
    out: dict[str, list[Utterance]] = {}
    rng_state = world.rng.getstate()
    for era, yr in sorted(eras.items()):
        lang_hash = sum(ord(c) * (i + 1) for i, c in enumerate(lang.lang_id))
        world.rng.seed(world.seed * 7 + (sum(ord(c) for c in era) * 131) % 1000
                       + lang_hash % 97)
        items: list[Utterance] = []
        for kind in ("declarative", "interrogative", "negative", "imperative",
                     "wh_question", "compound"):
            for _ in range(2):
                u = gen_sentence(world, lang, kind)
                if u:
                    items.append(u)
        u = gen_narrative(world, lang, 4)
        if u:
            items.append(u)
        items.extend(gen_dialogue(world, lang, 4))
        out[era] = items
    world.rng.setstate(rng_state)
    return out
