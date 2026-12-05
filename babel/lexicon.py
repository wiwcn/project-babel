"""PROJECT BABEL — 词汇引擎与概念本体。

* Ontology：独立于具体语言的概念层（可分化、可合并、可重组）。
* 词根生成：服从音系与音节结构，且全语言唯一。
* 派生构词：词缀法 + 复合法；每个派生词挂接新的下位概念。
* 词死亡/更替：低频词消亡，由新词根或既有词补位。
"""
from __future__ import annotations

from typing import Optional

from .core import Concept, LanguageState, Lexeme, Morpheme, Sense, WordForm, World
from .phonology import gen_syllable, is_legal_form

# ---------------------------------------------------------------- 概念种子


def _s(domain: str, ckind: str, *glosses: str):
    return [(g, domain, ckind) for g in glosses]


SEEDS: list[tuple[str, str, str]] = []
SEEDS += _s("pronoun", "function", "i", "you", "he/she", "we", "they", "this", "that",
            "who", "what", "where", "when", "how", "why")
SEEDS += _s("quantity", "quantity", "one", "two", "three", "four", "five", "six",
            "seven", "eight", "nine", "ten", "many", "few", "some", "all", "none",
            "other", "same", "half")
SEEDS += _s("person", "entity", "person", "man", "woman", "child", "baby", "boy",
            "girl", "elder", "ancestor", "mother", "father", "son", "daughter",
            "husband", "wife", "grandmother", "grandfather", "family")
SEEDS += _s("body", "entity", "head", "hair", "eye", "ear", "nose", "mouth", "tooth",
            "tongue", "hand", "finger", "foot", "leg", "arm", "belly", "heart",
            "blood", "bone", "skin", "flesh")
SEEDS += _s("animal", "entity", "animal", "dog", "wolf", "fox", "bear", "deer",
            "rabbit", "mouse", "bird", "eagle", "fish", "snake", "insect", "horse",
            "cow", "pig", "sheep", "goat", "chicken")
SEEDS += _s("plant", "entity", "plant", "tree", "forest", "leaf", "root", "seed",
            "grain", "wheat", "rice", "grass", "flower", "fruit", "berry")
SEEDS += _s("food", "entity", "food", "meat", "bread", "milk", "honey", "salt",
            "beer", "soup", "fat")
SEEDS += _s("nature", "entity", "fire", "water", "earth", "air", "wind", "rain",
            "snow", "ice", "cloud", "sun", "moon", "star", "sky", "night", "day",
            "dawn", "dusk", "river", "lake", "sea", "mountain", "stone", "sand",
            "smoke", "ash", "metal", "gold", "silver", "iron")
SEEDS += _s("artifact", "entity", "house", "door", "road", "bridge", "boat", "tool",
            "pot", "basket", "cloth", "clothing", "drum", "spear", "bow", "arrow",
            "shield", "medicine", "poison", "money", "wheel", "rope")
SEEDS += _s("space", "place", "village", "city", "country", "world", "path", "border",
            "market", "field", "side", "middle", "top", "bottom", "inside", "outside")
SEEDS += _s("time", "time", "year", "season", "spring", "summer", "autumn", "winter",
            "month", "week", "today", "yesterday", "tomorrow", "morning", "evening",
            "time", "always", "never")
SEEDS += _s("quality", "quality", "big", "small", "long", "short", "wide", "narrow",
            "heavy", "light", "fast", "slow", "hot", "cold", "warm", "cool", "dry",
            "wet", "new", "old", "good", "bad", "beautiful", "ugly", "sweet", "bitter",
            "sour", "salty", "sharp", "dull", "smooth", "rough", "clean", "dirty",
            "full", "empty", "straight", "curved", "round", "black", "white", "red",
            "green", "yellow", "blue", "gray", "color")
SEEDS += _s("action", "event", "be", "do", "make", "go", "come", "eat", "drink",
            "sleep", "wake", "see", "hear", "know", "think", "speak", "say", "give",
            "take", "steal", "kill", "die", "live", "burn", "cook", "hunt", "fish",
            "sow", "build", "weave", "carry", "wash", "sew", "fight", "rule", "love",
            "fear", "want", "can", "must", "open", "close", "break", "join", "divide",
            "gather", "scatter", "push", "pull", "lift", "drop", "hold", "tie",
            "cover", "hide", "seek", "find", "lose", "choose", "refuse", "accept",
            "promise", "betray", "help", "hinder", "teach", "learn", "ask", "answer",
            "call", "send", "wait", "follow", "lead", "walk", "run", "fly", "swim",
            "stand", "sit", "lie_down", "fall", "rise", "enter", "leave", "arrive")
SEEDS += _s("state", "event", "life", "death", "grow", "become", "change", "remain",
            "born", "sick", "health", "wound", "cure", "laugh", "cry", "smile", "tear",
            "breath", "angry", "joy", "sorrow", "afraid", "tired", "hungry", "thirsty")
SEEDS += _s("social", "relation", "king", "chief", "warrior", "slave", "friend",
            "enemy", "stranger", "guest", "work", "play", "dance", "song", "story",
            "law", "judge", "witness", "oath", "crime", "punishment", "sin", "shame",
            "honor", "mercy", "war", "peace", "alliance", "debt", "gift", "price",
            "power", "courage", "truth", "lie", "luck", "wisdom", "knowledge", "art")
SEEDS += _s("cognition", "relation", "name", "word", "language", "dream", "soul",
            "spirit", "god", "ghost", "mind", "memory", "meaning", "reason")

# 上下位关系提示（子 gloss -> 父 gloss）
PARENT_HINTS = {
    "dog": "animal", "wolf": "animal", "fox": "animal", "bear": "animal",
    "deer": "animal", "rabbit": "animal", "mouse": "animal", "bird": "animal",
    "eagle": "animal", "fish": "animal", "snake": "animal", "insect": "animal",
    "horse": "animal", "cow": "animal", "pig": "animal", "sheep": "animal",
    "goat": "animal", "chicken": "animal",
    "tree": "plant", "forest": "tree", "leaf": "tree", "root": "plant",
    "seed": "plant", "grain": "plant", "wheat": "grain", "rice": "grain",
    "grass": "plant", "flower": "plant", "fruit": "plant", "berry": "fruit",
    "meat": "food", "bread": "food", "milk": "food", "honey": "food",
    "salt": "food", "beer": "food", "soup": "food", "fat": "food",
    "fire": "nature", "water": "nature", "earth": "nature", "air": "nature",
    "wind": "nature", "rain": "nature", "snow": "nature", "ice": "nature",
    "cloud": "nature", "sun": "nature", "moon": "nature", "star": "nature",
    "sky": "nature", "night": "time", "day": "time", "dawn": "time", "dusk": "time",
    "river": "water", "lake": "water", "sea": "water", "mountain": "nature",
    "stone": "nature", "sand": "nature", "smoke": "fire", "ash": "fire",
    "metal": "nature", "gold": "metal", "silver": "metal", "iron": "metal",
    "house": "artifact", "door": "house", "road": "artifact", "bridge": "artifact",
    "boat": "artifact", "tool": "artifact", "pot": "artifact", "basket": "artifact",
    "cloth": "artifact", "clothing": "cloth", "drum": "artifact",
    "spear": "weapon", "bow": "weapon", "arrow": "weapon", "shield": "weapon",
    "weapon": "tool", "medicine": "artifact", "poison": "artifact",
    "money": "artifact", "wheel": "artifact", "rope": "artifact",
    "village": "space", "city": "space", "country": "space", "world": "space",
    "path": "space", "border": "space", "market": "space", "field": "space",
    "year": "time", "season": "time", "spring": "season", "summer": "season",
    "autumn": "season", "winter": "season", "month": "time", "week": "time",
    "today": "day", "yesterday": "day", "tomorrow": "day", "morning": "day",
    "evening": "day", "time": "time", "always": "time", "never": "time",
    "mother": "parent", "father": "parent", "son": "child", "daughter": "child",
    "child": "person", "baby": "child", "boy": "person", "girl": "person",
    "elder": "person", "ancestor": "person", "family": "person",
    "husband": "spouse", "wife": "spouse", "grandmother": "grandparent",
    "grandfather": "grandparent", "parent": "person", "spouse": "person",
    "child": "person", "grandparent": "person",
    "head": "body", "hair": "head", "eye": "body", "ear": "body", "nose": "face",
    "mouth": "face", "tooth": "mouth", "tongue": "mouth", "hand": "arm",
    "finger": "hand", "foot": "leg", "leg": "body", "arm": "body", "belly": "body",
    "heart": "body", "blood": "body", "bone": "body", "skin": "body",
    "flesh": "body", "face": "head",
    "black": "color", "white": "color", "red": "color", "green": "color",
    "yellow": "color", "blue": "color", "gray": "color",
    "death": "life", "die": "live", "live": "state", "grow": "change",
    "become": "change", "change": "state", "remain": "state",
    "song": "music", "music": "art", "story": "speech", "name": "word",
    "word": "speech", "language": "speech", "speech": "cognition",
    "dream": "sleep", "soul": "spirit", "god": "spirit", "ghost": "spirit",
    "mind": "cognition", "memory": "cognition", "meaning": "cognition",
    "reason": "cognition", "knowledge": "cognition", "wisdom": "knowledge",
    "truth": "meaning", "lie": "speech",
    "king": "ruler", "chief": "ruler", "ruler": "person", "warrior": "person",
    "slave": "person", "friend": "person", "enemy": "person", "stranger": "person",
    "guest": "person", "work": "action", "play": "action", "dance": "action",
    "law": "rule", "rule": "order", "order": "social", "judge": "person",
    "witness": "person", "oath": "promise", "crime": "act", "act": "action",
    "punishment": "action", "sin": "wrong", "wrong": "quality", "shame": "feeling",
    "honor": "quality", "mercy": "feeling", "war": "conflict", "conflict": "action",
    "peace": "state", "alliance": "relation", "relation": "social",
    "debt": "obligation", "obligation": "social", "gift": "transfer",
    "transfer": "action", "price": "value", "value": "quality",
    "power": "ability", "ability": "quality", "courage": "quality",
    "luck": "fortune", "fortune": "state", "art": "skill", "skill": "ability",
    "life": "state", "born": "begin", "begin": "change", "sick": "ill",
    "ill": "state", "health": "state", "wound": "injury", "injury": "harm",
    "harm": "bad", "cure": "heal", "heal": "change",
    "laugh": "express", "cry": "express", "express": "communicate",
    "communicate": "speech", "smile": "express", "tear": "water",
    "breath": "air", "angry": "feeling", "joy": "feeling", "sorrow": "feeling",
    "afraid": "fear", "fear": "feeling", "tired": "state", "hungry": "state",
    "thirsty": "state", "feeling": "state",
}

ANTONYM_PAIRS = [
    ("big", "small"), ("long", "short"), ("wide", "narrow"), ("heavy", "light"),
    ("fast", "slow"), ("hot", "cold"), ("warm", "cool"), ("dry", "wet"),
    ("new", "old"), ("good", "bad"), ("beautiful", "ugly"), ("sweet", "bitter"),
    ("sharp", "dull"), ("smooth", "rough"), ("clean", "dirty"), ("full", "empty"),
    ("straight", "curved"), ("black", "white"), ("open", "close"), ("break", "join"),
    ("give", "take"), ("come", "go"), ("life", "death"), ("war", "peace"),
    ("truth", "lie"), ("love", "hate"), ("friend", "enemy"), ("rise", "fall"),
    ("enter", "leave"), ("push", "pull"), ("buy", "sell"), ("top", "bottom"),
    ("inside", "outside"), ("man", "woman"), ("day", "night"), ("summer", "winter"),
    ("old", "young"), ("rich", "poor"), ("strong", "weak"), ("brave", "coward"),
]

METAPHOR_PAIRS = [
    ("mouth", "edge"), ("head", "top"), ("hand", "power"), ("heart", "center"),
    ("foot", "base"), ("sun", "day"), ("star", "fate"), ("fire", "anger"),
    ("water", "time"), ("road", "life"), ("seed", "idea"), ("light", "knowledge"),
    ("dark", "evil"), ("heavy", "difficult"), ("sharp", "clever"), ("cold", "enemy"),
    ("warm", "friend"), ("root", "origin"), ("branch", "family"), ("river", "time"),
    ("stone", "hard"), ("gold", "good"), ("blood", "kin"), ("bone", "self"),
    ("eye", "mind"), ("tongue", "language"), ("worm", "coward"), ("lion", "brave"),
    ("fox", "cunning"), ("dog", "follow"), ("snake", "danger"), ("eagle", "king"),
]

VALENCE = {}  # gloss -> +1/-1/0（用于褒化/贬化）
for _g in ("good", "beautiful", "clean", "sweet", "sharp", "smooth", "honest",
           "brave", "wise", "friend", "love", "joy", "peace", "mercy", "truth"):
    VALENCE[_g] = 1
for _g in ("bad", "ugly", "dirty", "bitter", "dull", "rough", "lie", "enemy",
           "hate", "war", "shame", "crime", "sin", "poison", "death"):
    VALENCE[_g] = -1

TABOO = {"death", "die", "corpse", "excrement", "sex", "devil"}

_DOMAIN_ANCHORS = {}
for _g, _d, _k in SEEDS:
    if _g in ("person", "animal", "plant", "food", "nature", "artifact", "space",
              "time", "quality", "action", "state", "social", "cognition", "body",
              "quantity", "pronoun"):
        _DOMAIN_ANCHORS[_d] = _g

_POS_BY_KIND = {"entity": "NOUN", "quality": "ADJ", "event": "VERB",
                "function": "PART", "quantity": "NUM", "relation": "VERB",
                "place": "NOUN", "time": "NOUN"}
_ANIMACY_BY_DOMAIN = {"person": "human", "body": "human", "animal": "animal"}


class Ontology:
    def __init__(self, world: World):
        self.world = world
        self.by_gloss: dict[str, str] = {}

    def build(self) -> None:
        w = self.world
        # 锚点概念
        for domain, anchor in sorted(_DOMAIN_ANCHORS.items()):
            if w.concept_by_gloss(anchor) is None:
                c = w.add_concept(anchor, domain, "entity" if domain not in ("pronoun", "quantity") else "function")
                self.by_gloss[anchor] = c.cid
        for gloss, domain, ckind in SEEDS:
            if w.concept_by_gloss(gloss) is not None:
                continue
            parents = []
            p = PARENT_HINTS.get(gloss)
            seen = set()
            while p and p not in seen:
                seen.add(p)
                pc = w.concept_by_gloss(p)
                if pc is None:
                    pd = dict(((g, d) for g, d, k in SEEDS)).get(p, ("cognition",))[0]
                    pk = dict(((g, k) for g, d, k in SEEDS)).get(p, ("relation",))[0]
                    pc = w.add_concept(p, pd, pk)
                    self.by_gloss[p] = pc.cid
                parents.append(pc.cid)
                p = PARENT_HINTS.get(p)
            c = w.add_concept(gloss, domain, ckind, parents=parents[:2])
            self.by_gloss[gloss] = c.cid
        # 反义关系
        for a, b in ANTONYM_PAIRS:
            ca, cb = w.concept_by_gloss(a), w.concept_by_gloss(b)
            if ca and cb:
                if cb.cid not in ca.antonyms:
                    ca.antonyms.append(cb.cid)
                if ca.cid not in cb.antonyms:
                    cb.antonyms.append(ca.cid)

    def cid(self, gloss: str) -> Optional[str]:
        return self.by_gloss.get(gloss)

    def new_concept(self, gloss: str, parent_cid: Optional[str], domain: str,
                    ckind: str) -> Concept:
        w = self.world
        c = w.add_concept(gloss, domain, ckind, parents=[parent_cid] if parent_cid else [])
        self.by_gloss.setdefault(gloss, c.cid)
        return c

    def children(self, cid: str) -> list[Concept]:
        return sorted((c for c in self.world.concepts.values() if cid in c.parents),
                      key=lambda c: c.gloss)


# ---------------------------------------------------------------- 词根与词条


def _existing_forms(lang: LanguageState) -> set[str]:
    s = set()
    for x in lang.lexemes.values():
        wf = x.current_form()
        if wf:
            s.add("".join(wf.segments))
    for m in lang.morphemes.values():
        s.add("".join(m.form))
    return s


def make_root_form(world: World, lang: LanguageState, nsyl: int = 1) -> list[str]:
    used = _existing_forms(lang)
    for _ in range(60):
        form = gen_syllable(world.rng, lang.phonemes, lang.syllable, nsyl=nsyl)
        if not is_legal_form(form, lang.phonemes, lang.syllable):
            continue
        if "".join(form) in used:
            continue
        return form
    # 兜底：加长
    return gen_syllable(world.rng, lang.phonemes, lang.syllable, nsyl=nsyl + 1)


def add_root_lexeme(world: World, lang: LanguageState, concept: Concept,
                    pos: Optional[str] = None, form: Optional[list[str]] = None,
                    register: str = "neutral") -> Lexeme:
    pos = pos or _POS_BY_KIND.get(concept.ckind, "NOUN")
    form = form or make_root_form(world, lang, nsyl=world.rng.choice([1, 1, 1, 2]))
    mid = world.nid("m")
    morph = Morpheme(mid=mid, form=list(form), gloss=concept.gloss, mtype="root",
                     pos=pos, born=world.year, etymon=f"E{concept.cid}")
    lang.morphemes[mid] = morph
    lid = world.nid("l")
    wf = WordForm(fid=world.nid("wf"), segments=list(form), year_from=world.year,
                  year_to=None, origin="proto")
    dom = concept.domain
    lex = Lexeme(
        lid=lid, lang=lang.lang_id, pos=pos, root_mid=mid, concept_id=concept.cid,
        senses=[Sense(concept_id=concept.cid, year_from=world.year)],
        forms=[wf],
        transitivity=("tr" if world.rng.random() < 0.5 else "intr") if pos == "VERB" else None,
        animacy=_ANIMACY_BY_DOMAIN.get(dom, "thing"),
        register=register, born=world.year, etymon=f"E{concept.cid}",
        freq=round(world.rng.uniform(0.1, 1.0), 4),
    )
    lang.lexemes[lid] = lex
    world.log("lexicon.birth", lang.lang_id,
              f"新词根 {''.join(form)}（{concept.gloss}）", payload={"lid": lid, "mid": mid})
    return lex


def initial_lexicon(world: World, lang: LanguageState, onto: Ontology, size: int) -> None:
    # 优先覆盖实体/动作/性质，再补功能词
    priority = sorted(world.concepts.values(),
                      key=lambda c: ({"entity": 0, "event": 1, "quality": 2}.get(c.ckind, 3), c.gloss))
    rest = sorted(world.concepts.values(), key=lambda c: c.gloss)
    ordered = priority + [c for c in rest if c not in priority]
    n = min(size, len(ordered))
    for i, c in enumerate(ordered[:n]):
        reg = "neutral"
        if c.gloss in TABOO:
            reg = "taboo"
        elif VALENCE.get(c.gloss):
            reg = "formal" if VALENCE[c.gloss] > 0 else "vulgar"
        add_root_lexeme(world, lang, c, register=reg)


def kill_word(world: World, lang: LanguageState, lex: Lexeme, cause: str) -> None:
    if lex.died is not None:
        return
    lex.died = world.year
    world.log("lexicon.death", lang.lang_id,
              f"词 {lex.surface()}（{world.concepts[lex.concept_id].gloss}）消亡：{cause}",
              payload={"lid": lex.lid, "cause": cause})


def update_form(world: World, lex: Lexeme, new_segs: list[str], ev: "Event") -> None:
    cur = lex.current_form()
    if cur is None:
        return
    cur.year_to = world.year
    wf = WordForm(fid=world.nid("wf"), segments=list(new_segs), year_from=world.year,
                  year_to=None, origin=ev.eid)
    lex.forms.append(wf)


# ---------------------------------------------------------------- 派生

DERIVATIONS = [
    {"cat": "AGENT", "from_pos": "VERB", "to_pos": "NOUN", "tmpl": "{g}-er",
     "animacy": "human"},
    {"cat": "PLACE", "from_pos": "VERB", "to_pos": "NOUN", "tmpl": "{g}-place",
     "animacy": "place"},
    {"cat": "NOMINAL", "from_pos": "VERB", "to_pos": "NOUN", "tmpl": "{g}-ing",
     "animacy": "thing"},
    {"cat": "CAUSATIVE", "from_pos": "VERB", "to_pos": "VERB", "tmpl": "cause-{g}",
     "animacy": None},
    {"cat": "DIMINUTIVE", "from_pos": "NOUN", "to_pos": "NOUN", "tmpl": "little-{g}",
     "animacy": None},
    {"cat": "AUGMENTATIVE", "from_pos": "NOUN", "to_pos": "NOUN", "tmpl": "big-{g}",
     "animacy": None},
    {"cat": "ABSTRACT", "from_pos": "ADJ", "to_pos": "NOUN", "tmpl": "{g}-ness",
     "animacy": "concept"},
]


def derive_word(world: World, lang: LanguageState, base: Lexeme, onto: Ontology,
                spec: dict) -> Optional[Lexeme]:
    parent_c = world.concepts[base.concept_id]
    gloss = spec["tmpl"].format(g=parent_c.gloss)
    if world.concept_by_gloss(gloss) is not None and \
       any(x.concept_id == world.concept_by_gloss(gloss).cid for x in lang.lexemes.values()):
        return None
    c = onto.new_concept(gloss, base.concept_id, parent_c.domain,
                         "entity" if spec["to_pos"] == "NOUN" else parent_c.ckind)
    stem = base.root_mid
    form = make_root_form(world, lang, nsyl=world.rng.choice([1, 1, 2]))
    # 复合/派生形式 = 基干 + 新语素
    mid = world.nid("m")
    morph = Morpheme(mid=mid, form=list(form), gloss=gloss, mtype="root",
                     pos=spec["to_pos"], born=world.year, etymon=base.etymon)
    lang.morphemes[mid] = morph
    wf = WordForm(fid=world.nid("wf"), segments=list(form), year_from=world.year,
                  year_to=None, origin="proto")
    lex = Lexeme(lid=world.nid("l"), lang=lang.lang_id, pos=spec["to_pos"],
                 root_mid=mid, concept_id=c.cid,
                 senses=[Sense(concept_id=c.cid, year_from=world.year)],
                 forms=[wf],
                 transitivity=("tr" if world.rng.random() < 0.5 else "intr") if spec["to_pos"] == "VERB" else None,
                 animacy=spec["animacy"] or "thing", born=world.year,
                 etymon=base.etymon, deriv_from=base.lid,
                 freq=round(base.freq * 0.5, 4))
    lang.lexemes[lex.lid] = lex
    world.log("lexicon.derivation", lang.lang_id,
              f"派生 {base.surface()} → {''.join(form)}（{gloss}，来自 {parent_c.gloss}）",
              payload={"from": base.lid, "to": lex.lid, "type": spec["cat"]})
    return lex
