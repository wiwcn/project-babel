"""PROJECT BABEL — 音系引擎。

职责：音素库存生成、音节结构与节律、词形合法性判定、音变规则匹配与应用、
程序化音变提议（保证数十万年模拟中音变源源不断）、形态音位修复。

音变模型说明：
* 词形 = list[pid]（音素 id 序列），一切操作针对音素序列而非拼写字符串。
* 规则 = TARGET -> REPL / LEFT _ RIGHT，匹配器支持具体音素、特征类 [+voice]、
  词界 #、以及零宽修饰（UNSTRESSED 等）。
* 每条规则有激活窗口 ACTIVE=[from,to]；窗口内每个 epoch 对每个词形按概率
  独立尝试（词汇扩散 + 新语法学派规律性的折中）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from .core import (CANDIDATE_CONSONANTS, CANDIDATE_VOWELS, FEATURE_NAMES,
                   PHONEME_FEATURES, Phoneme, SyllableStructure, World,
                   feat_match, phon_kind, sonority)

# ---------------------------------------------------------------- 库存生成

# 自然类分组，按比例抽样以保证库存结构真实
_CONS_GROUPS = {
    "stop": ["p", "b", "t", "d", "k", "g", "ʔ"],
    "nasal": ["m", "n", "ŋ"],
    "fric": ["s", "z", "ʃ", "ʒ", "f", "v", "θ", "ð", "x", "ɣ", "h"],
    "affric": ["ts", "dz", "tʃ", "dʒ"],
    "liquid": ["l", "r", "ɾ"],
    "glide": ["w", "j"],
}
_VOWEL_GROUPS = {
    "front": ["i", "e", "ɛ", "y"],
    "central": ["a", "ə", "ɨ"],
    "back": ["ɑ", "o", "ɔ", "u", "ʉ"],
}


def _pick_group(rng: random.Random, group: list[str], kmin: int, kmax: int) -> list[str]:
    k = rng.randint(kmin, min(kmax, len(group)))
    return sorted(rng.sample(group, k))


def generate_inventory(world: World, cfg) -> dict[str, Phoneme]:
    """生成音素库存。可用 config.initial_consonants/vowels 显式指定。"""
    if cfg.initial_consonants:
        cons = list(cfg.initial_consonants)
    else:
        cons = []
        for g, (lo, hi) in {"stop": (3, 6), "nasal": (1, 3), "fric": (2, 5),
                            "affric": (0, 2), "liquid": (1, 3), "glide": (1, 2)}.items():
            cons.extend(_pick_group(world.rng, _CONS_GROUPS[g], lo, hi))
        # 保底：至少一组最小对立
        for anchor in ("p", "t", "k", "m", "n", "s"):
            if anchor not in cons and world.rng.random() < 0.8:
                cons.append(anchor)
        cons = sorted(set(cons))
    if cfg.initial_vowels:
        vows = list(cfg.initial_vowels)
    else:
        vows = []
        for g, (lo, hi) in {"front": (1, 3), "central": (1, 2), "back": (1, 3)}.items():
            vows.extend(_pick_group(world.rng, _VOWEL_GROUPS[g], lo, hi))
        vows = sorted(set(vows))
    inv: dict[str, Phoneme] = {}
    for pid in cons + vows:
        if pid not in PHONEME_FEATURES:
            continue
        f = dict(PHONEME_FEATURES[pid])
        inv[pid] = Phoneme(pid=pid, feats=f, kind=phon_kind(pid))
    if len([p for p in inv.values() if p.kind == "vowel"]) < 2:
        inv["a"] = Phoneme("a", dict(PHONEME_FEATURES["a"]), "vowel")
    return inv


# ---------------------------------------------------------------- 音节

def parse_syllable_pattern(pattern: str) -> SyllableStructure:
    """解析 (C)(C)V(C) 风格的音节模板。"""
    s = pattern.replace(" ", "")
    onset_max, coda_max, onset_required, max_nucleus = 1, 0, False, 1
    if "(C)" in s.split("V")[0]:
        head = s.split("V")[0]
        onset_max = head.count("(C)")
        onset_required = "(C)" not in head and "C" in head
        if head.strip("()") == "C":
            onset_required = "(" not in head
    if "V+" in s or "VV" in s:
        max_nucleus = 2
    tail = s.split("V")[-1]
    coda_max = tail.count("(C)")
    if "C+" in tail:
        coda_max = 2
    allow_stops = True
    return SyllableStructure(onset_max=max(1, onset_max), coda_max=coda_max,
                             onset_required=onset_required, max_nucleus=max_nucleus,
                             allow_codas_stops=allow_stops)


def syllabify(form: list[str], inv: dict[str, Phoneme],
              syl: SyllableStructure) -> Optional[list[list[str]]]:
    """把词形切为音节；不合法返回 None。"""
    if not form:
        return None
    kinds = [inv[p].kind if p in inv else "?" for p in form]
    if "?" in kinds or "vowel" not in kinds:
        return None
    out: list[list[str]] = []
    i, n = 0, len(form)
    while i < n:
        onset: list[str] = []
        while i < n and kinds[i] != "vowel" and len(onset) < syl.onset_max:
            onset.append(form[i])
            i += 1
        nucleus: list[str] = []
        while i < n and kinds[i] == "vowel" and len(nucleus) < syl.max_nucleus:
            nucleus.append(form[i])
            i += 1
        if not nucleus:
            return None
        coda: list[str] = []
        while i < n and kinds[i] != "vowel" and len(coda) < syl.coda_max:
            coda.append(form[i])
            i += 1
        if syl.onset_required and not onset:
            return None
        out.append(onset + nucleus + coda)
    if not out:
        return None
    # 簇响度序列检查
    for s in out:
        on = [p for p in s[:len(s)] if inv[p].kind != "vowel"]
        # 重新精确划分 onset/coda
        vidx = [j for j, p in enumerate(s) if inv[p].kind == "vowel"]
        o = s[:vidx[0]]
        c = s[vidx[-1] + 1:]
        if len(o) >= 2:
            seq = [sonority(p) for p in o]
            if any(seq[j] >= seq[j + 1] for j in range(len(seq) - 1)):
                return None
        if len(c) >= 2:
            seq = [sonority(p) for p in c]
            if any(seq[j] <= seq[j + 1] for j in range(len(seq) - 1)):
                return None
    return out


def is_legal_form(form: list[str], inv: dict[str, Phoneme],
                  syl: SyllableStructure) -> bool:
    return syllabify(form, inv, syl) is not None


def gen_syllable(rng: random.Random, inv: dict[str, Phoneme],
                 syl: SyllableStructure, nsyl: int = 1) -> list[str]:
    """生成符合音节结构的随机音节序列。"""
    vowels = sorted(p for p, ph in inv.items() if ph.kind == "vowel")
    cons = sorted(p for p, ph in inv.items() if ph.kind != "vowel")
    codas_pref = sorted(p for p in cons if inv[p].kind in ("liquid", "glide")) + cons
    out: list[str] = []
    for _ in range(nsyl):
        onset: list[str] = []
        if syl.onset_required or rng.random() < 0.75:
            k = min(rng.choice([1, 1, 1, 1, 2]), syl.onset_max)
            tries = 0
            while len(onset) < k and tries < 8:
                tries += 1
                cand = rng.choice(cons)
                if not onset or sonority(cand) > sonority(onset[-1]):
                    onset.append(cand)
        nuc = [rng.choice(vowels)]
        if syl.max_nucleus > 1 and rng.random() < 0.12:
            nuc.append(rng.choice(vowels))
        coda: list[str] = []
        if syl.coda_max > 0 and rng.random() < 0.45:
            coda.append(rng.choice(codas_pref))
            if syl.coda_max > 1 and rng.random() < 0.15:
                cand = rng.choice(cons)
                if sonority(cand) < sonority(coda[0]):
                    coda.append(cand)
        out.extend(onset + nuc + coda)
    return out


def stress_index(form: list[str], inv: dict[str, Phoneme],
                 syl: SyllableStructure, mode: str) -> Optional[int]:
    """返回重读音节的索引（无重音返回 None）。"""
    syls = syllabify(form, inv, syl)
    if not syls:
        return None
    if mode == "initial":
        return 0
    if mode == "final":
        return len(syls) - 1
    if mode == "penult" and len(syls) >= 2:
        return len(syls) - 2
    return 0 if mode == "penult" else None


def repair_form(form: list[str], inv: dict[str, Phoneme],
                syl: SyllableStructure) -> Optional[list[str]]:
    """形态音位修复：元音 hiatus 加滑音、超长 onset 插 ə，直至合法或放弃。"""
    f = list(form)
    for _ in range(6):
        if is_legal_form(f, inv, syl):
            return f
        kinds = [inv[p].kind if p in inv else "?" for p in f]
        if "?" in kinds:
            return None
        # V.V -> Vj/Vw/V
        done = False
        for i in range(len(f) - 1):
            if kinds[i] == "vowel" and kinds[i + 1] == "vowel":
                ins = "j" if inv[f[i + 1]].feats.get("front", "-") == "+" else "w"
                if "j" not in inv:
                    ins = "ə"
                f = f[:i + 1] + [ins] + f[i + 1:]
                done = True
                break
        if done:
            continue
        syls = syllabify(f, inv, syl)
        if syls is None:
            # 尝试删除造成非法的辅音
            for i in range(len(f)):
                if kinds[i] != "vowel":
                    g = f[:i] + f[i + 1:]
                    if is_legal_form(g, inv, syl):
                        return g
            return None
    return None if not is_legal_form(f, inv, syl) else f


# ---------------------------------------------------------------- 音变规则

@dataclass
class SegMatcher:
    token: str                       # pid 或 '#'
    feats: Optional[dict[str, str]] = None   # 特征类，如 {'voice': '+'}

    def match(self, form: list[str], pos: int) -> bool:
        if self.token == "#":
            return False
        if pos < 0 or pos >= len(form):
            return False
        ph = form[pos]
        if self.feats is None:
            return ph == self.token
        f = PHONEME_FEATURES.get(ph)
        return f is not None and feat_match(self.feats, f)


def parse_matcher_list(text: str) -> list[SegMatcher]:
    """'[+voice -nasal] p #' -> [SegMatcher(...)]"""
    out: list[SegMatcher] = []
    text = text.strip()
    if not text:
        return out
    buf = ""
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "[":
            j = text.index("]", i)
            inner = text[i + 1:j]
            feats = {}
            for tok in inner.split():
                tok = tok.strip()
                if not tok:
                    continue
                if tok.startswith("+"):
                    feats[tok[1:]] = "+"
                elif tok.startswith("-"):
                    feats[tok[1:]] = "-"
                else:
                    feats[tok] = "+"
            out.append(SegMatcher(token="", feats=feats))
            i = j + 1
        else:
            out.append(SegMatcher(token=ch, feats=None))
            i += 1
    return out


@dataclass
class SoundChange:
    rid: str
    name: str
    target: list[SegMatcher]
    repl: list[str]                 # 音素 id 序列（空=删除）
    left: list[SegMatcher]          # 紧邻左侧
    right: list[SegMatcher]         # 紧邻右侧（第一个token最靠近目标）
    prob: float                     # 每词形每 epoch 概率
    active_from: int
    active_to: int
    priority: int = 10
    unstressed_only: bool = False
    word_initial: bool = False
    word_final: bool = False
    applied_count: int = 0

    def describe(self) -> str:
        def ms(ms_list):
            return "".join(m.token if m.token else "[" + " ".join(
                f"{k}{'+' if v == '+' else '-'}" for k, v in sorted(m.feats.items())) + "]"
                for m in ms_list)
        return (f"{ms(self.target)} -> {''.join(self.repl) if self.repl else '∅'}"
                f" / {ms(self.left)} _ {ms(self.right)}")


def make_change(rid: str, name: str, target: str, repl: str, left: str, right: str,
                prob: float, active_from: int, active_to: int,
                priority: int = 10, **flags) -> SoundChange:
    return SoundChange(
        rid=rid, name=name,
        target=parse_matcher_list(target),
        repl=list(repl.replace(" ", "")),
        left=parse_matcher_list(left), right=parse_matcher_list(right),
        prob=prob, active_from=active_from, active_to=active_to,
        priority=priority,
        unstressed_only=flags.get("unstressed_only", False),
        word_initial=flags.get("word_initial", False),
        word_final=flags.get("word_final", False),
    )


def _env_ok(env: list[SegMatcher], form: list[str], start: int, end: int,
            side: str) -> bool:
    """side='left': env 匹配到 start 之前（env[-1] 最靠近目标）。right 同理。"""
    if side == "left":
        pos = start - 1
        for m in reversed(env):
            if m.token == "#":
                if pos != -1:
                    return False
                continue
            if pos < 0 or not m.match(form, pos):
                return False
            pos -= 1
        return True
    else:
        pos = end
        for m in env:
            if m.token == "#":
                if pos != len(form):
                    return False
                continue
            if pos >= len(form) or not m.match(form, pos):
                return False
            pos += 1
        return True


def find_matches(change: SoundChange, form: list[str]) -> list[tuple[int, int]]:
    """返回所有非重叠匹配区间 (start, end_exclusive)。"""
    tlen = len(change.target)
    if tlen == 0:
        return []
    out: list[tuple[int, int]] = []
    i = 0
    while i + tlen <= len(form):
        if all(change.target[j].match(form, i + j) for j in range(tlen)):
            if _env_ok(change.left, form, i, i + tlen, "left") and \
               _env_ok(change.right, form, i, i + tlen, "right"):
                if change.word_initial and i != 0:
                    pass
                else:
                    out.append((i, i + tlen))
                    i += tlen
                    continue
        i += 1
    return out


def apply_change_to_form(change: SoundChange, form: list[str],
                         inv: dict[str, Phoneme], syl: SyllableStructure,
                         stress_mode: str) -> Optional[list[str]]:
    """应用一条音变到一个词形；不发生变化返回 None。"""
    matches = find_matches(change, form)
    if not matches:
        return None
    if change.unstressed_only:
        s_idx = stress_index(form, inv, syl, stress_mode)
        if s_idx is not None:
            keep = []
            for (a, b) in matches:
                # 计算该位置所属音节
                pre = len(syllabify(form[:a], inv, syl) or [])
                if pre == s_idx:
                    continue
                keep.append((a, b))
            matches = keep
            if not matches:
                return None
    new: list[str] = []
    last = 0
    for (a, b) in matches:
        new.extend(form[last:a])
        new.extend(change.repl)
        last = b
    new.extend(form[last:])
    if not new:
        return None
    if not is_legal_form(new, inv, syl):
        rep = repair_form(new, inv, syl)
        if rep is None:
            return None
        new = rep
    if new == form:
        return None
    return new


# ---------------------------------------------------------------- 程序化音变提议

_LENITION_ENVS = [("", "V_V"), ("V", "V"), ("", "#")]
_V_OF = lambda inv: sorted(p for p, ph in inv.items() if ph.kind == "vowel")
_C_OF = lambda inv: sorted(p for p, ph in inv.items() if ph.kind != "vowel")


def _propose_once(world: World, lang, inv: dict[str, Phoneme],
                  syl: SyllableStructure, rid: str) -> Optional[SoundChange]:
    """从类型学合理的音变库中程序化抽取一条候选变化（可能不可行）。"""
    rng = world.rng
    vowels = _V_OF(inv)
    cons = _C_OF(inv)
    if not vowels or not cons:
        return None
    V = lambda: rng.choice(vowels)
    C = lambda: rng.choice(cons)
    voiceless_stops = [p for p in cons if PHONEME_FEATURES[p].get("cont") == "-"
                      and PHONEME_FEATURES[p].get("delrel") == "-"
                      and PHONEME_FEATURES[p].get("voice") == "-"]
    voiced_cons = [p for p in cons if PHONEME_FEATURES[p].get("voice") == "+"]
    fricatives = [p for p in cons if PHONEME_FEATURES[p].get("cont") == "+"]
    nasals = [p for p in cons if PHONEME_FEATURES[p].get("nasal") == "+"]
    liquids = [p for p in cons if PHONEME_FEATURES[p].get("lateral") == "+"
               or PHONEME_FEATURES[p].get("tap") == "+"
               or (PHONEME_FEATURES[p].get("son") == "+" and PHONEME_FEATURES[p].get("cont") == "+")]

    options = ["lenition", "assim_voice", "final_devoice", "nasal_assim",
               "vowel_reduction", "palatalization", "deletion_final", "epenthesis",
               "metathesis", "chain_shift"]
    kind = rng.choice(options)
    yr = world.year
    if kind == "lenition" and voiceless_stops:
        t = rng.choice(voiceless_stops)
        repl = rng.choice(["f", "h", "x", "θ", ""])
        repl = repl if repl in inv or repl == "" else "h"
        return make_change(rid, f"lenition of {t}", t, repl, V(), V(),
                           prob=rng.uniform(0.05, 0.25), active_from=yr,
                           active_to=yr + rng.randint(300, 1200))
    if kind == "assim_voice" and voiced_cons and voiceless_stops:
        t = rng.choice(voiceless_stops)
        v = rng.choice(voiced_cons)
        return make_change(rid, f"voicing of {t} before {v}", t, v, "", v,
                           prob=rng.uniform(0.1, 0.3), active_from=yr,
                           active_to=yr + rng.randint(200, 800))
    if kind == "final_devoice" and voiced_cons:
        pairs = [("b", "p"), ("d", "t"), ("g", "k"), ("z", "s"),
                 ("ʒ", "ʃ"), ("v", "f"), ("ð", "θ"), ("ɣ", "x"),
                 ("dz", "ts"), ("dʒ", "tʃ")]
        valid = [(a, b) for a, b in pairs if a in inv and b in inv]
        if not valid:
            return None
        a, b = rng.choice(valid)
        return make_change(rid, f"final devoicing {a}->{b}", a, b, "", "#",
                           prob=rng.uniform(0.1, 0.3), active_from=yr,
                           active_to=yr + rng.randint(300, 900))
    if kind == "nasal_assim" and nasals and voiceless_stops:
        n = rng.choice(nasals)
        st = rng.choice(voiceless_stops)
        mapped = {"labial": "m", "coronal": "n", "dorsal": "ŋ"}[place_name(st)]
        if mapped not in inv:
            mapped = "n" if "n" in inv else None
            if mapped is None:
                return None
        return make_change(rid, f"nasal place assimilation before {st}", n, mapped,
                           "", st, prob=rng.uniform(0.15, 0.35),
                           active_from=yr, active_to=yr + rng.randint(200, 700))
    if kind == "vowel_reduction":
        if "ə" not in inv:
            return None
        return make_change(rid, "vowel reduction to schwa", "[+syll]", "ə", "", "",
                           prob=rng.uniform(0.05, 0.2), active_from=yr,
                           active_to=yr + rng.randint(400, 1200),
                           unstressed_only=True)
    if kind == "palatalization" and voiceless_stops:
        t = rng.choice(voiceless_stops)
        front_v = [v for v in vowels if PHONEME_FEATURES[v].get("back") == "-"]
        if not front_v:
            return None
        fv = rng.choice(front_v)
        repl = "tʃ" if t in ("t", "d") else ("ʃ" if t == "s" else "x")
        if repl not in inv:
            repl = "ʃ" if "ʃ" in inv else None
            if repl is None:
                return None
        return make_change(rid, f"palatalization of {t} before {fv}", t, repl, "", fv,
                           prob=rng.uniform(0.1, 0.3), active_from=yr,
                           active_to=yr + rng.randint(300, 1000))
    if kind == "deletion_final":
        coda_cons = [p for p in cons if sonority(p) <= 4]
        if not coda_cons:
            return None
        t = rng.choice(coda_cons)
        return make_change(rid, f"loss of final {t}", t, "", "", "#",
                           prob=rng.uniform(0.1, 0.3), active_from=yr,
                           active_to=yr + rng.randint(400, 1100))
    if kind == "epenthesis":
        t = rng.choice(cons)
        ep = "ə" if "ə" in inv else rng.choice(vowels)
        return make_change(rid, f"epenthesis in cluster with {t}", t, t + ep, C(), C(),
                           prob=rng.uniform(0.1, 0.25), active_from=yr,
                           active_to=yr + rng.randint(300, 900))
    if kind == "metathesis" and len(cons) >= 1:
        t = rng.choice(cons)
        v = V()
        return make_change(rid, f"metathesis {t}{v}", f"{t}{v}", f"{v}{t}", "", "",
                           prob=rng.uniform(0.05, 0.15), active_from=yr,
                           active_to=yr + rng.randint(200, 700))
    if kind == "chain_shift" and len(vowels) >= 3:
        vs = sorted(vowels, key=lambda p: (PHONEME_FEATURES[p].get("high", "-"),
                                           PHONEME_FEATURES[p].get("back", "-")))
        t = rng.choice(vs)
        idx = (vs.index(t) + 1) % len(vs)
        tgt = vs[idx]
        if tgt == t:
            return None
        return make_change(rid, f"vowel shift {t}->{tgt}", t, tgt, "", "",
                           prob=rng.uniform(0.05, 0.15), active_from=yr,
                           active_to=yr + rng.randint(400, 1400))
    return None


def propose_sound_change(world: World, lang, inv: dict[str, Phoneme],
                          syl: SyllableStructure, rid: str) -> Optional[SoundChange]:
    """抽取一条对当前词库真实可发生的音变（过滤死规则，保证演化不停滞）。"""
    forms: list[list[str]] = []
    for lid in sorted(lang.lexemes):
        lx = lang.lexemes[lid]
        if lx.died is not None:
            continue
        wf = lx.current_form()
        if wf is not None and wf.segments:
            forms.append(list(wf.segments))
        if len(forms) >= 120:
            break
    if not forms:
        return None
    for _ in range(24):
        ch = _propose_once(world, lang, inv, syl, rid)
        if ch is None:
            continue
        for f in forms:
            if find_matches(ch, f):
                return ch
    return None


def place_name(pid: str) -> str:
    f = PHONEME_FEATURES.get(pid, {})
    if f.get("labial") == "+":
        return "labial"
    if f.get("coronal") == "+":
        return "coronal"
    if f.get("dorsal") == "+":
        return "dorsal"
    return "coronal"
