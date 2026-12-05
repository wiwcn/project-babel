"""PROJECT BABEL — 核心数据模型与特征系统。

本模块定义全系统共享的强类型数据结构：音素/特征、音节结构、词素、词汇、
概念、形态与句法参数、语言状态、历史事件，以及承载一切的 World 容器。

设计约束：
* 一切随机性经由 World.rng（random.Random(seed)），禁止全局 random。
* 一切实体带唯一 id、出生/消亡时间与来源事件 id，保证历史可追溯。
* 所有映射遍历一律 sorted()，保证确定性。
"""
from __future__ import annotations

import copy
import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Any, Optional

# ---------------------------------------------------------------- 特征系统

FEATURE_NAMES = [
    "cons", "son", "syll", "cont", "delrel",
    "voice", "spread", "constricted", "nasal", "strident",
    "lateral", "tap", "labial", "round", "coronal",
    "anterior", "distributed", "dorsal", "high", "low", "back", "tense",
]

# pid -> 特征字典（'+'/'-'，未列出的特征视为 '-'）
_PHON: dict[str, dict[str, str]] = {}


def _ph(pid: str, **kw: str) -> None:
    d = {f: "-" for f in FEATURE_NAMES}
    d.update(kw)
    _PHON[pid] = d


# 塞音 / 爆破
_ph("p", cons="+", son="-", cont="-", delrel="-", labial="+")
_ph("b", cons="+", son="-", cont="-", delrel="-", labial="+", voice="+")
_ph("t", cons="+", son="-", cont="-", delrel="-", coronal="+", anterior="+")
_ph("d", cons="+", son="-", cont="-", delrel="-", coronal="+", anterior="+", voice="+")
_ph("ʈ", cons="+", son="-", cont="-", delrel="-", coronal="+", distributed="+")
_ph("ɖ", cons="+", son="-", cont="-", delrel="-", coronal="+", distributed="+", voice="+")
_ph("k", cons="+", son="-", cont="-", delrel="-", dorsal="+")
_ph("g", cons="+", son="-", cont="-", delrel="-", dorsal="+", voice="+")
_ph("q", cons="+", son="-", cont="-", delrel="-", dorsal="+", back="+")
_ph("ʔ", cons="+", son="-", cont="-", delrel="-", constricted="+")
# 鼻音
_ph("m", cons="+", son="+", nasal="+", labial="+")
_ph("n", cons="+", son="+", nasal="+", coronal="+", anterior="+")
_ph("ɳ", cons="+", son="+", nasal="+", coronal="+", distributed="+")
_ph("ŋ", cons="+", son="+", nasal="+", dorsal="+")
# 擦音
_ph("s", cons="+", son="-", cont="+", strident="+", coronal="+", anterior="+")
_ph("z", cons="+", son="-", cont="+", strident="+", coronal="+", anterior="+", voice="+")
_ph("ʃ", cons="+", son="-", cont="+", strident="+", coronal="-", distributed="+")
_ph("ʒ", cons="+", son="-", cont="+", strident="+", coronal="-", distributed="+", voice="+")
_ph("f", cons="+", son="-", cont="+", labial="+")
_ph("v", cons="+", son="-", cont="+", labial="+", voice="+")
_ph("θ", cons="+", son="-", cont="+", coronal="+", distributed="+")
_ph("ð", cons="+", son="-", cont="+", coronal="+", distributed="+", voice="+")
_ph("x", cons="+", son="-", cont="+", dorsal="+")
_ph("ɣ", cons="+", son="-", cont="+", dorsal="+", voice="+")
_ph("χ", cons="+", son="-", cont="+", dorsal="+", back="+")
_ph("h", cons="+", son="-", cont="+", spread="+")
_ph("ɦ", cons="+", son="-", cont="+", spread="+", voice="+")
# 塞擦音
_ph("ts", cons="+", son="-", cont="-", delrel="+", strident="+", coronal="+", anterior="+")
_ph("dz", cons="+", son="-", cont="-", delrel="+", strident="+", coronal="+", anterior="+", voice="+")
_ph("tʃ", cons="+", son="-", cont="-", delrel="+", strident="+", coronal="-", distributed="+")
_ph("dʒ", cons="+", son="-", cont="-", delrel="+", strident="+", coronal="-", distributed="+", voice="+")
# 流音 / 滑音
_ph("l", cons="+", son="+", cont="+", lateral="+", coronal="+", anterior="+")
_ph("r", cons="+", son="+", cont="+", coronal="+")            # 近音 ɹ
_ph("ɾ", cons="+", son="+", cont="-", tap="+", coronal="+")
_ph("j", cons="+", son="+", cont="+", dorsal="+", high="+")
_ph("w", cons="+", son="+", cont="+", labial="+", round="+", dorsal="+", high="+")
# 元音
_VOWELS = {
    "i": {"high": "+", "tense": "+"},
    "e": {"tense": "+"},
    "ɛ": {},
    "a": {"low": "+"},
    "ɑ": {"low": "+", "back": "+"},
    "o": {"back": "+", "round": "+", "tense": "+"},
    "ɔ": {"back": "+", "round": "+"},
    "u": {"high": "+", "back": "+", "round": "+", "tense": "+"},
    "ə": {},
    "ɨ": {"high": "+", "tense": "+"},
    "ʉ": {"high": "+", "round": "+", "tense": "+"},
    "y": {"high": "+", "round": "+", "tense": "+"},
    "ø": {"round": "+", "tense": "+"},
}
for _v, _kw in _VOWELS.items():
    _ph(_v, cons="-", son="+", syll="+", cont="+", **_kw)

PHONEME_FEATURES: dict[str, dict[str, str]] = dict(_PHON)

CANDIDATE_CONSONANTS = ["p", "b", "t", "d", "k", "g", "ʔ", "m", "n", "ŋ", "s", "z",
                        "ʃ", "ʒ", "f", "v", "θ", "ð", "x", "ɣ", "h", "ts", "dz",
                        "tʃ", "dʒ", "l", "r", "ɾ", "w", "j"]
CANDIDATE_VOWELS = ["i", "e", "ɛ", "a", "ɑ", "o", "ɔ", "u", "ə", "ɨ"]


def feat_match(pattern: dict[str, str], feats: dict[str, str]) -> bool:
    """pattern 中每个特征都在 feats 中取相同值（缺失视为 '-'）。"""
    return all(feats.get(k, "-") == v for k, v in pattern.items())


def phon_kind(pid: str) -> str:
    f = PHONEME_FEATURES[pid]
    if f.get("syll") == "+":
        return "vowel"
    if f.get("nasal") == "+":
        return "nasal"
    if f.get("son") == "+" and f.get("cons") == "+":
        # 舌冠/舌面高响音为滑音，其余响音（边/闪/颤）为流音
        return "glide" if f.get("high") == "+" else "liquid"
    return "cons"


_SONORITY_CACHE: dict[str, int] = {}


def sonority(pid: str) -> int:
    if pid in _SONORITY_CACHE:
        return _SONORITY_CACHE[pid]
    f = PHONEME_FEATURES[pid]
    if f.get("syll") == "+":
        s = 10
    elif f.get("nasal") == "+":
        s = 6
    elif f.get("lateral") == "+" or f.get("tap") == "+":
        s = 7
    elif f.get("labial") == "+" and f.get("cont") == "+" and f.get("son") == "+":
        s = 8   # w
    elif f.get("dorsal") == "+" and f.get("cont") == "+" and f.get("son") == "+" and f.get("high") == "+":
        s = 8   # j
    elif f.get("cont") == "+" and f.get("delrel") == "-":
        s = 4 if f.get("strident") != "+" else 5
    elif f.get("cont") == "-" and f.get("delrel") == "+":
        s = 4   # 塞擦
    else:
        s = 3   # 塞音
    _SONORITY_CACHE[pid] = s
    return s


# ---------------------------------------------------------------- 数据结构

@dataclass
class Phoneme:
    pid: str
    feats: dict[str, str]
    kind: str  # 'cons' | 'vowel' | 'glide' | 'liquid'


@dataclass
class SyllableStructure:
    onset_max: int = 1
    coda_max: int = 0
    onset_required: bool = False
    max_nucleus: int = 1
    allow_codas_stops: bool = True

    def describe(self) -> str:
        if self.onset_required:
            o = "C" * self.onset_max
        elif self.onset_max <= 2:
            o = "(C)" * self.onset_max
        else:
            o = "(C)(C)(C)"
        n = "V" if self.max_nucleus == 1 else "V+"
        if self.coda_max == 0:
            c = ""
        elif self.coda_max == 1:
            c = "(C)"
        else:
            c = "(C)(C)"
        return o + n + c


@dataclass
class Morpheme:
    mid: str
    form: list[str]              # 底层形式（音素 id 序列）
    gloss: str
    mtype: str                   # root|prefix|suffix|particle|clitic
    pos: Optional[str] = None
    cats: dict[str, str] = field(default_factory=dict)
    born: int = 0
    etymon: Optional[str] = None


@dataclass
class Sense:
    concept_id: str
    year_from: int
    event_id: Optional[str] = None
    note: str = ""


@dataclass
class WordForm:
    fid: str
    segments: list[str]
    year_from: int
    year_to: Optional[int]
    origin: str                  # 事件 id 或 'proto'


@dataclass
class Lexeme:
    lid: str
    lang: str
    pos: str                     # NOUN/VERB/ADJ/ADV/NUM/PRON/PART/CLIT
    root_mid: str
    concept_id: str              # 原始概念
    senses: list[Sense] = field(default_factory=list)
    forms: list[WordForm] = field(default_factory=list)
    transitivity: Optional[str] = None   # intr/tr/np
    animacy: Optional[str] = None        # human/animal/thing/concept
    register: str = "neutral"
    born: int = 0
    died: Optional[int] = None
    etymon: Optional[str] = None         # 原始词根 id（跨语言追溯锚点）
    deriv_from: Optional[str] = None     # 派生来源 lexeme id
    source_lang: Optional[str] = None    # 借词来源语言
    freq: float = 0.0                    # 词频代理（不规则/语法化选择依据）
    irregular: dict[str, Any] = field(default_factory=dict)

    def current_form(self, year: Optional[int] = None) -> Optional[WordForm]:
        for wf in reversed(self.forms):
            if wf.year_to is None and (year is None or wf.year_from <= year):
                return wf
            if year is not None and wf.year_from <= year and (wf.year_to is None or year < wf.year_to):
                return wf
        return self.forms[-1] if self.forms else None

    def surface(self, year: Optional[int] = None) -> str:
        wf = self.current_form(year)
        return "".join(wf.segments) if wf else ""


@dataclass
class Concept:
    cid: str
    gloss: str
    domain: str
    ckind: str                   # entity|quality|event|relation|function|quantity
    parents: list[str] = field(default_factory=list)
    antonyms: list[str] = field(default_factory=list)


@dataclass
class Event:
    eid: str
    year: int
    etype: str
    lang: str
    summary: str
    payload: dict[str, Any] = field(default_factory=dict)
    rule: Optional[str] = None
    prev_hash: str = ""
    hash: str = ""


@dataclass
class MorphSpec:
    mtype: str = "agglutinative"        # isolating|agglutinative|fusional|polysynthetic
    order: str = "suffix"               # suffix|prefix
    affixes: dict[str, str] = field(default_factory=dict)   # "POS|CAT=VAL" -> morpheme mid
    fusion: float = 0.0                 # 0..1 融合度（影响书写合并概率）
    slot_order: dict[str, list[str]] = field(default_factory=dict)
    irregulars: dict[str, str] = field(default_factory=dict)  # lid -> 特殊形式


@dataclass
class SyntaxSpec:
    order: tuple = ("S", "O", "V")
    adposition: str = "post"            # pre|post
    adj_noun: str = "n-adj"             # adj-n|n-adj
    gen_noun: str = "n-gen"             # gen-n|n-gen
    question: str = "particle"          # particle|invert
    q_particle_mid: Optional[str] = None
    negation: str = "pre"               # pre|post
    neg_particle_mid: Optional[str] = None
    rel_clause: str = "post"            # pre|post
    copula: Optional[str] = None        # 系词 morpheme mid（None=零系词）
    fixed_order: bool = False           # 格标记脱落后语序固定


@dataclass
class LanguageState:
    lang_id: str
    parent_id: Optional[str]
    name: str
    variety_level: str = "language"     # language|dialect
    born: int = 0
    died: Optional[int] = None
    phonemes: dict[str, Phoneme] = field(default_factory=dict)
    syllable: SyllableStructure = field(default_factory=SyllableStructure)
    stress: str = "initial"             # initial|final|penult|none
    morphemes: dict[str, Morpheme] = field(default_factory=dict)
    lexemes: dict[str, Lexeme] = field(default_factory=dict)
    morph: MorphSpec = field(default_factory=MorphSpec)
    syntax: SyntaxSpec = field(default_factory=SyntaxSpec)
    innovations: list[str] = field(default_factory=list)   # 区别性创新 event id
    active_rules: dict[str, Any] = field(default_factory=dict)  # rid -> rule dict


# ---------------------------------------------------------------- 配置

@dataclass
class BabelConfig:
    seed: int = 1
    years: int = 10000
    world_name: str = "Proto-Babel"
    initial_consonants: Optional[list] = None
    initial_vowels: Optional[list] = None
    syllable_pattern: str = "(C)V(C)"
    stress: str = "initial"
    tone: bool = False
    morph_type: str = "agglutinative"
    morph_order: str = "suffix"
    syntax_order: str = "SOV"
    adposition: str = "post"
    adj_noun: str = "n-adj"
    gen_noun: str = "n-gen"
    question: str = "particle"
    negation: str = "pre"
    lexicon_size: int = 260
    change_rate: float = 1.0
    sem_rate: float = 1.0
    dialect_enabled: bool = True
    max_varieties: int = 5
    split_threshold: int = 5
    contact_base: float = 0.5
    group_count: int = 3
    snapshot_every: int = 5000
    notes: dict = field(default_factory=dict)


# ---------------------------------------------------------------- World

class World:
    """一次模拟世界的全部状态。确定性来源：seed。"""

    def __init__(self, config: BabelConfig):
        self.config = config
        self.seed = config.seed
        self.rng = random.Random(config.seed)
        self.year = 0
        self.languages: dict[str, LanguageState] = {}
        self.events: list[Event] = []
        self.concepts: dict[str, Concept] = {}
        self.tree_root: Optional[str] = None
        self.variety_parent: dict[str, str] = {}      # dialect node -> parent language id
        self._counters: dict[str, int] = {}
        self.snapshots: dict[int, dict] = {}          # year -> deepcopy(languages)
        self.checkpoints: dict[str, Any] = {}

    # ---- id
    def nid(self, prefix: str = "x") -> str:
        n = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = n
        return f"{prefix}{n:04d}"

    # ---- 事件
    def log(self, etype: str, lang: str, summary: str,
             payload: Optional[dict] = None, rule: Optional[str] = None) -> Event:
        prev = self.events[-1].hash if self.events else ""
        ev = Event(eid=self.nid("ev"), year=self.year, etype=etype, lang=lang,
                   summary=summary, payload=payload or {}, rule=rule, prev_hash=prev)
        blob = json.dumps([ev.eid, ev.year, ev.etype, ev.lang, ev.summary,
                           ev.payload, ev.rule, prev], sort_keys=True, ensure_ascii=False)
        ev.hash = hashlib.sha256(blob.encode("utf-8")).hexdigest()
        self.events.append(ev)
        return ev

    # ---- 概念
    def add_concept(self, gloss: str, domain: str, ckind: str,
                    parents: Optional[list] = None, antonyms: Optional[list] = None) -> Concept:
        cid = self.nid("c")
        c = Concept(cid=cid, gloss=gloss, domain=domain, ckind=ckind,
                    parents=list(parents or []), antonyms=list(antonyms or []))
        self.concepts[cid] = c
        return c

    def concept_by_gloss(self, gloss: str) -> Optional[Concept]:
        for cid in sorted(self.concepts):
            if self.concepts[cid].gloss == gloss:
                return self.concepts[cid]
        return None

    # ---- 快照 / 回滚
    def take_snapshot(self) -> None:
        self.snapshots[self.year] = copy.deepcopy(self.languages)

    def rollback(self, year: int) -> int:
        keys = [y for y in sorted(self.snapshots) if y <= year]
        if not keys:
            raise ValueError(f"no snapshot at or before year {year}")
        y = keys[-1]
        self.languages = copy.deepcopy(self.snapshots[y])
        self.year = y
        self.events = [e for e in self.events if e.year <= y]
        # 重建 id 计数下界，避免回滚后 id 冲突
        for ev in self.events:
            pre, num = _split_id(ev.eid)
            self._counters[pre] = max(self._counters.get(pre, 0), num)
        return y

    # ---- 统计
    def total_lexemes(self, alive_only: bool = True) -> int:
        n = 0
        for lid in sorted(self.languages):
            lg = self.languages[lid]
            if alive_only and lg.died is not None:
                continue
            n += sum(1 for x in lg.lexemes.values() if x.died is None)
        return n


def _split_id(s: str) -> tuple[str, int]:
    i = len(s)
    while i > 0 and s[i - 1].isdigit():
        i -= 1
    try:
        return s[:i], int(s[i:])
    except ValueError:
        return s, 0


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
