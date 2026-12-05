"""PROJECT BABEL — 规则描述语言 DSL。

语法（行敏感；`#` 独立成行时为注释，值位置可作词界符号 `#`）：

    LANGUAGE Proto-A {
        PHONOLOGY {
            CONSONANTS: p t k m n s        # 缺省 AUTO = 由种子程序化生成
            VOWELS: a i u
            SYLLABLE: (C)V(C)
            STRESS: initial
            TONE: false
        }
        MORPHOLOGY {
            TYPE: AGGLUTINATIVE            # ISOLATING|AGGLUTINATIVE|FUSIONAL|POLYSYNTHETIC
            ORDER: SUFFIX                  # SUFFIX|PREFIX
            AFFIX NOUN NUMBER=PLURAL: -na
            AFFIX VERB TENSE=PAST: -ta
        }
        SYNTAX {
            ORDER: SOV                     # SOV|SVO|VSO|VOS|OVS|OSV
            ADPOSITION: POST               # PRE|POST
            ADJ_NOUN: N-ADJ                # ADJ-N|N-ADJ
            GEN_NOUN: N-GEN
            QUESTION: PARTICLE             # PARTICLE|INVERT
            NEGATION: PRE                  # PRE|POST
        }
        EVOLUTION {
            PHONO_RATE: 1.0
            SOUND_CHANGE { TARGET: p  REPLACEMENT: f  LEFT: ""  RIGHT: _i
                           PROB: 0.4  ACTIVE: 0-2000  PRIORITY: 10 }
            SEMANTIC_SHIFT { FROM: stone TO: tool TYPE: METAPHOR }
        }
        DIALECT { ENABLED: true GROUPS: 3 SPLIT_THRESHOLD: 5 CONTACT: 0.5 }
        SIMULATION { YEARS: 100000 SEED: 7 }
    }

校验：必填项、枚举、数值范围、未知键警告、音变规则冲突检测（同 TARGET/LEFT/RIGHT
视为冲突；PRIORITY 高者优先；部分重叠给警告）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------- 词法

_SYMS = {"{", "}", ":", ",", "/", "_", "[", "]", "+", "-", ">", "(", ")", "=", "#"}


def tokenize(text: str) -> list[tuple[str, str, int]]:
    """-> [(kind, value, line)]，kind ∈ IDENT/NUMBER/STRING/SYM/NL。"""
    out: list[tuple[str, str, int]] = []
    i, line = 0, 1
    line_start = True
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\n":
            out.append(("NL", "\n", line))
            line += 1
            line_start = True
            i += 1
        elif ch in " \t\r":
            i += 1
        elif ch == "#" and line_start:
            # 注释独占一行（`#` 为行首非空白字符）
            while i < n and text[i] != "\n":
                i += 1
        elif ch == '"':
            j = i + 1
            buf = ""
            line_start = False
            while j < n and text[j] != '"':
                if text[j] == "\n":
                    raise DSLSyntaxError(line, "字符串跨行")
                buf += text[j]
                j += 1
            out.append(("STRING", buf, line))
            i = j + 1
        elif ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
            j = i
            line_start = False
            while j < n and (text[j].isdigit() or text[j] == "."):
                j += 1
            out.append(("NUMBER", text[i:j], line))
            i = j
        elif ch.isalpha() or ch == "_":
            j = i
            line_start = False
            while j < n and (text[j].isalnum() or text[j] in "_-"):
                j += 1
            out.append(("IDENT", text[i:j], line))
            i = j
        elif ch == "-" and i + 1 < n and text[i + 1] == ">":
            out.append(("SYM", "->", line))
            line_start = False
            i += 2
        elif ch in _SYMS:
            out.append(("SYM", ch, line))
            line_start = False
            i += 1
        else:
            raise DSLSyntaxError(line, f"非法字符 {ch!r}")
    return out


class DSLSyntaxError(Exception):
    def __init__(self, line: int, msg: str):
        super().__init__(f"DSL 语法错误 (第 {line} 行): {msg}")


# ---------------------------------------------------------------- AST

@dataclass
class Entry:
    key: str
    sub: Optional[str]          # 限定符，如 "NOUN NUMBER=PLURAL"
    values: list[str]
    opts: dict[str, "Entry"]
    opts_multi: dict[str, list["Entry"]] = field(default_factory=dict)
    line: int = 0


@dataclass
class Section:
    name: str
    entries: dict[str, Entry] = field(default_factory=dict)   # key(+sub) -> Entry
    multi: dict[str, list[Entry]] = field(default_factory=dict)  # 同键重复条目
    line: int = 0


@dataclass
class Program:
    sections: dict[str, Section] = field(default_factory=dict)
    language_sections: list[Section] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class Parser:
    def __init__(self, tokens: list[tuple[str, str, int]]):
        self.toks = tokens
        self.pos = 0
        self.prog = Program()

    def peek(self, k: int = 0) -> Optional[tuple[str, str, int]]:
        p = self.pos + k
        return self.toks[p] if p < len(self.toks) else None

    def next(self) -> Optional[tuple[str, str, int]]:
        t = self.peek()
        if t:
            self.pos += 1
        return t

    def skip_nl(self) -> None:
        while self.peek() and self.peek()[0] == "NL":
            self.next()

    def skip_comment(self) -> None:
        """整行注释：`#` 起至行尾。"""
        while self.peek() and self.peek()[:2] == ("SYM", "#"):
            self.next()
            while self.peek() and self.peek()[0] != "NL":
                self.next()

    def parse(self) -> Program:
        self.skip_nl()
        while self.peek():
            self.skip_comment()
            self.skip_nl()
            t = self.next()
            if t is None or t[0] == "NL":
                continue
            if t[0] != "IDENT":
                self.prog.errors.append(f"第 {t[2]} 行: 期望区块名，得到 {t[1]!r}")
                continue
            name = t[1].upper()
            self.skip_nl()
            # 可选标题（如语言名 LANGUAGE Proto-A { ... }）
            title = None
            if self.peek() and self.peek()[0] in ("IDENT", "STRING") \
                    and self.peek(1) and self.peek(1)[1] == "{":
                tt = self.next()
                title = (tt[1], tt[2])
            nt = self.peek()
            if nt is None or nt[1] != "{":
                self.prog.errors.append(f"第 {t[2]} 行: 区块 {name} 缺少 '{{'")
                continue
            sec = self.parse_block(name, t[2])
            if name == "LANGUAGE":
                if title is not None:
                    sec.entries.setdefault("NAME", Entry(
                        key="NAME", sub=None, values=[title[0]], opts={},
                        opts_multi={}, line=title[1]))
                self.prog.language_sections.append(sec)
            self.prog.sections[name] = sec
            self.skip_nl()
        return self.prog

    def parse_block(self, name: str, line: int) -> Section:
        self.next()  # '{'
        sec = Section(name=name, line=line)
        while True:
            self.skip_nl()
            self.skip_comment()
            self.skip_nl()
            t = self.peek()
            if t is None:
                self.prog.errors.append(f"区块 {name} 未闭合")
                break
            if t[1] == "}":
                self.next()
                break
            if t[0] != "IDENT":
                self.prog.errors.append(f"第 {t[2]} 行: 忽略符号 {t[1]!r}")
                self.next()
                continue
            key = self.next()[1].upper()
            kline = t[2]
            sub_parts: list[str] = []
            while True:
                nt = self.peek()
                if nt is None or nt[0] == "NL":
                    break
                if nt[0] == "IDENT":
                    sub_parts.append(self.next()[1].upper())
                elif nt[0] == "SYM" and nt[1] == "=":
                    sub_parts.append(self.next()[1])
                else:
                    break
            sub = " ".join(sub_parts) if sub_parts else None
            nt = self.peek()
            if nt and nt[1] == ":":
                self.next()
                vals = self.read_values()
                e = Entry(key=key, sub=sub, values=vals, opts={}, line=kline)
                self._store(sec, e)
            elif nt and nt[1] == "{":
                child = self.parse_block(key, kline)
                e = Entry(key=key, sub=sub, values=[], opts=child.entries,
                          opts_multi=child.multi, line=kline)
                self._store(sec, e)
            else:
                self.prog.warnings.append(f"第 {kline} 行: {key} 缺少 ':' 或 '{{'，已忽略")
        return sec

    def read_values(self) -> list[str]:
        vals: list[str] = []
        buf: list[str] = []
        while True:
            t = self.peek()
            if t is None or t[0] == "NL":
                break
            if t[1] == "}":
                break
            if t[1] == "[":
                # 特征类整体作为一个值
                grp = "["
                self.next()
                while True:
                    u = self.next()
                    if u is None:
                        raise DSLSyntaxError(t[2], "类标记未闭合 ]")
                    if u[1] == "]":
                        break
                    grp += u[1]
                grp += "]"
                buf.append(grp)
            elif (t[0] == "IDENT" and self.peek(1)
                  and self.peek(1)[1] in (":", "{")):
                # 同一行上的下一条语句开始
                break
            else:
                buf.append(self.next()[1])
        return buf

    @staticmethod
    def _store(sec: Section, e: Entry) -> None:
        k = e.key if e.sub is None else f"{e.key}|{e.sub}"
        if k in sec.entries:
            sec.multi.setdefault(k, [sec.entries[k]]).append(e)
        else:
            sec.entries[k] = e


def parse_dsl(text: str) -> Program:
    return Parser(tokenize(text)).parse()


# ---------------------------------------------------------------- 规范化

_ENUMS = {
    ("PHONOLOGY", "STRESS"): ["INITIAL", "FINAL", "PENULT", "FREE", "NONE"],
    ("MORPHOLOGY", "TYPE"): ["ISOLATING", "AGGLUTINATIVE", "FUSIONAL", "POLYSYNTHETIC"],
    ("MORPHOLOGY", "ORDER"): ["SUFFIX", "PREFIX"],
    ("SYNTAX", "ADPOSITION"): ["PRE", "POST"],
    ("SYNTAX", "ADJ_NOUN"): ["ADJ-N", "N-ADJ"],
    ("SYNTAX", "GEN_NOUN"): ["GEN-N", "N-GEN"],
    ("SYNTAX", "QUESTION"): ["PARTICLE", "INVERT"],
    ("SYNTAX", "NEGATION"): ["PRE", "POST"],
    ("SYNTAX", "REL_CLAUSE"): ["PRE", "POST"],
    ("SYNTAX", "COPULA"): ["YES", "NO"],
}
_KNOWN = {
    "LANGUAGE": {"NAME"},
    "PHONOLOGY": {"CONSONANTS", "VOWELS", "AUTO", "SYLLABLE", "STRESS", "TONE",
                  "ONSET_MAX", "CODA_MAX"},
    "MORPHOLOGY": {"TYPE", "ORDER", "IRREGULAR_RATE", "FUSION", "AFFIX"},
    "SYNTAX": {"ORDER", "ADPOSITION", "ADJ_NOUN", "GEN_NOUN", "QUESTION", "NEGATION",
               "REL_CLAUSE", "COPULA"},
    "EVOLUTION": {"PHONO_RATE", "LEX_RATE", "SEM_RATE", "SYN_RATE", "SOUND_CHANGE",
                  "SEMANTIC_SHIFT", "CHANGE_RATE"},
    "DIALECT": {"ENABLED", "GROUPS", "SPLIT_THRESHOLD", "CONTACT", "MAX_VARIETIES"},
    "SIMULATION": {"YEARS", "SEED"},
}


@dataclass
class SoundChangeSpec:
    rid: str
    name: str
    target: str
    repl: str
    left: str
    right: str
    prob: float
    active_from: int
    active_to: int
    priority: int = 10
    flags: dict = field(default_factory=dict)


@dataclass
class SpecProgram:
    language_name: str = "Proto-Babel"
    phonology: dict = field(default_factory=dict)
    morphology: dict = field(default_factory=dict)
    syntax: dict = field(default_factory=dict)
    sound_changes: list = field(default_factory=list)
    semantic_shifts: list = field(default_factory=list)
    rates: dict = field(default_factory=dict)
    dialect: dict = field(default_factory=dict)
    simulation: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _num(v: str, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _entries_of(sec: Section, key: str) -> list[Entry]:
    out: list[Entry] = []
    seen = set()
    if key in sec.entries:
        out.append(sec.entries[key])
        seen.add(id(sec.entries[key]))
    for e in sec.multi.get(key, []):
        if id(e) not in seen:
            out.append(e)
            seen.add(id(e))
    return out


def _as_section(entries: list[Entry]) -> Section:
    """把若干同名区块 Entry 的内部条目合并为一个 Section。"""
    s = Section(name="merged", line=0)
    for ent in entries:
        for k, e in sorted(ent.opts.items()):
            Parser._store(s, e)
        for k, lst in sorted(ent.opts_multi.items()):
            for e in lst:
                Parser._store(s, e)
    return s


def normalize(prog: Program) -> SpecProgram:
    spec = SpecProgram(errors=list(prog.errors), warnings=list(prog.warnings))
    if not prog.language_sections:
        spec.errors.append("缺少 LANGUAGE 区块")
        return spec
    merged = Section(name="LANGUAGE", line=0)
    seen = set()
    for s in prog.language_sections:
        items = list(s.entries.values()) + [e for lst in s.multi.values() for e in lst]
        for e in items:
            if id(e) in seen:
                continue
            seen.add(id(e))
            Parser._store(merged, e)
    sec = merged
    if "NAME" in sec.entries:
        spec.language_name = sec.entries["NAME"].values[0]

    ph = _as_section(_entries_of(sec, "PHONOLOGY"))
    if ph:
        for k, e in sorted(ph.entries.items()):
            base = k.split("|")[0]
            if base not in _KNOWN["PHONOLOGY"]:
                spec.warnings.append(f"PHONOLOGY 未知键 {base}")
            if base == "CONSONANTS" and e.values != ["AUTO"]:
                spec.phonology["consonants"] = e.values
            elif base == "VOWELS" and e.values != ["AUTO"]:
                spec.phonology["vowels"] = e.values
            elif base == "SYLLABLE":
                spec.phonology["syllable"] = "".join(e.values)
            elif base == "STRESS":
                v = e.values[0].lower() if e.values else "initial"
                if v.upper() not in _ENUMS[("PHONOLOGY", "STRESS")]:
                    spec.warnings.append(f"STRESS 非法值 {v}")
                spec.phonology["stress"] = v
            elif base == "TONE":
                spec.phonology["tone"] = e.values[0].lower() in ("true", "yes", "1")
            elif base in ("ONSET_MAX", "CODA_MAX"):
                spec.phonology[base.lower()] = int(_num(e.values[0], 1))

    mo = _as_section(_entries_of(sec, "MORPHOLOGY"))
    if mo:
        affixes = []
        for k, e in sorted(mo.entries.items()):
            base = k.split("|")[0]
            if base not in _KNOWN["MORPHOLOGY"]:
                spec.warnings.append(f"MORPHOLOGY 未知键 {base}")
            if base == "TYPE":
                v = e.values[0].upper()
                if v not in _ENUMS[("MORPHOLOGY", "TYPE")]:
                    spec.warnings.append(f"TYPE 非法值 {v}")
                spec.morphology["type"] = v.lower()
            elif base == "ORDER":
                spec.morphology["order"] = e.values[0].lower()
            elif base == "IRREGULAR_RATE":
                spec.morphology["irregular_rate"] = _num(e.values[0], 0.05)
            elif base == "FUSION":
                spec.morphology["fusion"] = _num(e.values[0], 0.0)
            elif base == "AFFIX" and e.sub:
                # sub: "NOUN NUMBER=PLURAL" / "NOUN NUMBER = PLURAL"
                words = e.sub.split()
                pos = words[0] if words else "NOUN"
                kv = e.sub.replace(" ", "").split("=")
                if len(kv) >= 2:
                    cat = words[1] if len(words) > 1 else "CASE"
                    val = kv[-1].upper()
                else:
                    cat, val = "CASE", "NOM"
                val = {"PLURAL": "PLUR", "SINGULAR": "SG",
                       "FUTURE": "FUT", "PAST": "PAST"}.get(val, val)
                affixes.append({"pos": pos, "cat": cat.upper(), "val": val,
                                "form": "".join(e.values)})
        spec.morphology.setdefault("affixes", []).extend(affixes)

    sy = _as_section(_entries_of(sec, "SYNTAX"))
    if sy:
        for k, e in sorted(sy.entries.items()):
            base = k.split("|")[0]
            if base not in _KNOWN["SYNTAX"]:
                spec.warnings.append(f"SYNTAX 未知键 {base}")
                continue
            if base == "ORDER":
                o = "".join(e.values).upper()
                if o not in ("SOV", "SVO", "VSO", "VOS", "OVS", "OSV"):
                    spec.warnings.append(f"ORDER 非法值 {o}")
                else:
                    spec.syntax["order"] = o
            elif base in _ENUMS[("SYNTAX", base)]:
                key = base.lower()
                allowed = [x.lower() for x in _ENUMS[("SYNTAX", base)]]
                v = e.values[0].lower()
                if v not in allowed:
                    spec.warnings.append(f"{base} 非法值 {v}")
                spec.syntax[key] = v
            elif base == "COPULA":
                spec.syntax["copula"] = e.values[0].lower() in ("true", "yes", "1")

    ev = _as_section(_entries_of(sec, "EVOLUTION"))
    if ev:
        idx = 0
        ev_items: list[Entry] = []
        seen_e: set[int] = set()
        for e in list(ev.entries.values()) + [x for lst in ev.multi.values() for x in lst]:
            if id(e) not in seen_e:
                seen_e.add(id(e))
                ev_items.append(e)
        for e in sorted(ev_items, key=lambda x: (x.line, x.key)):
            k = f"{e.key}|{e.sub}" if e.sub else e.key
            base = k.split("|")[0]
            if base not in _KNOWN["EVOLUTION"]:
                spec.warnings.append(f"EVOLUTION 未知键 {base}")
            if base in ("PHONO_RATE", "LEX_RATE", "SEM_RATE", "SYN_RATE", "CHANGE_RATE"):
                spec.rates[base.lower()] = _num(e.values[0], 1.0)
            elif base == "SOUND_CHANGE":
                idx += 1
                o = e.opts
                def gv(name, default):
                    ent = o.get(name)
                    return "".join(ent.values) if ent else default
                act = gv("ACTIVE", "0-999999")
                if "-" in act:
                    a, b = act.split("-", 1)
                    af, at = int(_num(a, 0)), int(_num(b, 999999))
                else:
                    af, at = int(_num(act, 0)), int(_num(act, 0)) + 500
                spec.sound_changes.append(SoundChangeSpec(
                    rid=f"rule{idx:03d}", name=gv("NAME", f"sound change {idx}"),
                    target=gv("TARGET", ""), repl=gv("REPLACEMENT", ""),
                    left=gv("LEFT", ""), right=gv("RIGHT", ""),
                    prob=_num(gv("PROB", "0.2"), 0.2),
                    active_from=af, active_to=at,
                    priority=int(_num(gv("PRIORITY", "10"), 10)),
                    flags={"unstressed_only": gv("UNSTRESSED", "false").lower() in ("true", "yes", "1")},
                ))
            elif base == "SEMANTIC_SHIFT":
                o = e.opts
                def gv2(name, default):
                    ent = o.get(name)
                    return "".join(ent.values) if ent else default
                spec.semantic_shifts.append({
                    "from": gv2("FROM", ""), "to": gv2("TO", ""),
                    "type": gv2("TYPE", "METAPHOR").upper(),
                    "active": gv2("ACTIVE", "0-999999"),
                })

    # 语言区块内的嵌套 DIALECT / SIMULATION 与顶层同名区块合并
    di = _as_section(_entries_of(sec, "DIALECT"))
    if prog.sections.get("DIALECT"):
        for k, e in sorted(prog.sections["DIALECT"].entries.items()):
            Parser._store(di, e)
    if di.entries or di.multi:
        for k, e in sorted(di.entries.items()):
            base = k.split("|")[0]
            if base not in _KNOWN["DIALECT"]:
                spec.warnings.append(f"DIALECT 未知键 {base}")
                continue
            v = "".join(e.values)
            if base == "ENABLED":
                spec.dialect["enabled"] = v.lower() in ("true", "yes", "1")
            elif base in ("GROUPS", "SPLIT_THRESHOLD", "MAX_VARIETIES"):
                spec.dialect[base.lower()] = int(_num(v, 1))
            elif base == "CONTACT":
                spec.dialect["contact"] = _num(v, 0.5)

    si = _as_section(_entries_of(sec, "SIMULATION"))
    if prog.sections.get("SIMULATION"):
        for k, e in sorted(prog.sections["SIMULATION"].entries.items()):
            Parser._store(si, e)
    if si.entries or si.multi:
        for k, e in sorted(si.entries.items()):
            base = k.split("|")[0]
            if base == "YEARS":
                spec.simulation["years"] = int(_num("".join(e.values), 10000))
            elif base == "SEED":
                spec.simulation["seed"] = int(_num("".join(e.values), 0))

    # ---- 冲突检测
    seen = {}
    for sc in spec.sound_changes:
        key = (sc.target, sc.left, sc.right)
        if key in seen and not (sc.flags.get("unstressed_only")):
            spec.warnings.append(
                f"音变规则冲突：{seen[key]} 与 {sc.rid} 目标/环境相同"
                f"（{sc.target}->{sc.repl} / {sc.left}_{sc.right}）；高优先级优先")
        seen.setdefault(key, sc.rid)

    if spec.errors:
        spec.errors.extend(prog.errors)
    return spec


def default_spec(rng_seed: int = 0) -> SpecProgram:
    """无 DSL 时的全默认规格（具体参数由 World 的种子程序化决定）。"""
    return SpecProgram(language_name="Proto-Babel")


def load_program(text: Optional[str]) -> SpecProgram:
    if text is None:
        return default_spec()
    prog = parse_dsl(text)
    return normalize(prog)
