"""PROJECT BABEL — 总编排引擎。

职责：种子→配置→初始语言自举（音系→词汇→形态→句法）→演化主循环→
形式化验证→导出完整语言档案。用户入口 run_simulation(seed, years)。
"""
from __future__ import annotations

import os
import random
from typing import Optional

from .core import BabelConfig, LanguageState, MorphSpec, SyntaxSpec, World
from .dialect import DialectEngine
from .dsl import SpecProgram, load_program
from .evolution import EvolutionEngine
from .lexicon import Ontology, initial_lexicon
from .morphology import build_morphology, mark_irregulars
from .phonology import generate_inventory, parse_syllable_pattern
from .syntax import gen_declarative
from .corpus import roundtrip_check

_SYLLABLE_PATTERNS = ["(C)V", "(C)V(C)", "(C)(C)V", "(C)(C)V(C)"]
_ORDERS = ["SOV"] * 5 + ["SVO"] * 4 + ["VSO"] * 2 + ["VOS", "OVS", "OSV"]
_MORPH_TYPES = ["agglutinative"] * 5 + ["fusional"] * 3 + ["isolating"] * 2 + ["polysynthetic"]
_STRESS = ["initial", "penult", "final", "none"]
_ADPOS = ["post", "pre"]


def make_config(seed: int, spec: SpecProgram, years: Optional[int] = None) -> BabelConfig:
    """程序化默认值（由种子决定）＋ DSL 覆盖。"""
    rng = random.Random((seed * 1000003) ^ 0xBABE1)
    cfg = BabelConfig(seed=seed)
    cfg.world_name = spec.language_name or "Proto-Babel"
    cfg.syllable_pattern = rng.choice(_SYLLABLE_PATTERNS)
    cfg.stress = rng.choice(_STRESS)
    cfg.morph_type = rng.choice(_MORPH_TYPES)
    cfg.morph_order = rng.choice(["suffix"] * 6 + ["prefix"])
    cfg.syntax_order = rng.choice(_ORDERS)
    cfg.adposition = rng.choice(_ADPOS)
    cfg.adj_noun = rng.choice(["n-adj", "adj-n"])
    cfg.gen_noun = rng.choice(["n-gen", "gen-n"])
    cfg.question = rng.choice(["particle", "invert"])
    cfg.negation = rng.choice(["pre", "post"])
    cfg.tone = False
    cfg.lexicon_size = rng.randint(200, 320)
    cfg.change_rate = 1.0
    cfg.sem_rate = 1.0
    cfg.dialect_enabled = True
    cfg.max_varieties = rng.randint(3, 6)
    cfg.split_threshold = rng.randint(4, 8)
    cfg.contact_base = rng.uniform(0.4, 0.7)
    cfg.group_count = 3

    ph = spec.phonology
    if "consonants" in ph:
        cfg.initial_consonants = list(ph["consonants"])
    if "vowels" in ph:
        cfg.initial_vowels = list(ph["vowels"])
    if "syllable" in ph:
        cfg.syllable_pattern = ph["syllable"]
    if "stress" in ph:
        cfg.stress = ph["stress"]
    if "tone" in ph:
        cfg.tone = bool(ph["tone"])
    if "onset_max" in ph or "coda_max" in ph:
        base = parse_syllable_pattern(cfg.syllable_pattern)
        from .core import SyllableStructure
        cfg.syllable_pattern = SyllableStructure(
            onset_max=int(ph.get("onset_max", base.onset_max)),
            coda_max=int(ph.get("coda_max", base.coda_max))).describe()

    mo = spec.morphology
    if "type" in mo:
        cfg.morph_type = mo["type"]
    if "order" in mo:
        cfg.morph_order = mo["order"]
    cfg.notes["irregular_rate"] = float(mo.get("irregular_rate", 0.06))

    sy = spec.syntax
    if "order" in sy:
        cfg.syntax_order = sy["order"]
    if "adposition" in sy:
        cfg.adposition = sy["adposition"]
    if "adj_noun" in sy:
        cfg.adj_noun = sy["adj_noun"]
    if "gen_noun" in sy:
        cfg.gen_noun = sy["gen_noun"]
    if "question" in sy:
        cfg.question = sy["question"]
    if "negation" in sy:
        cfg.negation = sy["negation"]
    if "rel_clause" in sy:
        cfg.notes["rel_clause"] = sy["rel_clause"]
    if "copula" in sy:
        cfg.notes["copula"] = sy["copula"]

    cfg.change_rate = float(spec.rates.get("phono_rate", spec.rates.get("change_rate", 1.0)))
    cfg.sem_rate = float(spec.rates.get("sem_rate", 1.0))

    di = spec.dialect
    if "enabled" in di:
        cfg.dialect_enabled = bool(di["enabled"])
    if "groups" in di:
        cfg.group_count = int(di["groups"])
    if "max_varieties" in di:
        cfg.max_varieties = int(di["max_varieties"])
    if "split_threshold" in di:
        cfg.split_threshold = int(di["split_threshold"])
    if "contact" in di:
        cfg.contact_base = float(di["contact"])

    cfg.years = int(spec.simulation.get("years", years if years else 10000))
    if years is not None:
        cfg.years = years
    return cfg


def bootstrap(world: World, spec: SpecProgram):
    """从极少初始条件建立完整初始语言（层次：音系→词汇→形态→句法）。"""
    cfg = world.config
    lang_id = world.nid("lang")
    lang = LanguageState(lang_id=lang_id, parent_id=None,
                         name=cfg.world_name, born=0)
    world.languages[lang_id] = lang
    world.tree_root = lang_id

    # 1) 音系
    lang.phonemes = generate_inventory(world, cfg)
    lang.syllable = parse_syllable_pattern(cfg.syllable_pattern)
    lang.stress = cfg.stress
    nv = len([p for p in lang.phonemes.values() if p.kind == "vowel"])
    nc = len(lang.phonemes) - nv
    world.log("phonology.inventory", lang_id,
              f"音素库存生成：辅音 {nc}，元音 {nv}；音节 {lang.syllable.describe()}"
              f"；重音 {cfg.stress}",
              payload={"consonants": nc, "vowels": nv,
                       "syllable": lang.syllable.describe(), "stress": cfg.stress})

    # 2) 概念本体 + 基础词汇
    onto = Ontology(world)
    onto.build()
    world.log("ontology.build", lang_id,
              f"概念本体建立：{len(world.concepts)} 个概念",
              payload={"concepts": len(world.concepts)})
    initial_lexicon(world, lang, onto, cfg.lexicon_size)

    # 3) 形态系统
    affix_spec = spec.morphology.get("affixes") if isinstance(spec.morphology.get("affixes"), list) else None
    lang.morph = build_morphology(world, lang, cfg, affix_spec)
    mark_irregulars(world, lang, float(cfg.notes.get("irregular_rate", 0.06)))

    # 4) 句法系统
    lang.syntax = SyntaxSpec(
        order=tuple(cfg.syntax_order),
        adposition=cfg.adposition,
        adj_noun=cfg.adj_noun, gen_noun=cfg.gen_noun,
        question=cfg.question, negation=cfg.negation,
        rel_clause=str(cfg.notes.get("rel_clause", "post")),
        copula=(get_copula_mid(world, lang) if cfg.notes.get("copula", True) else None))
    world.log("syntax.build", lang_id,
              f"句法系统建立：基本语序 {cfg.syntax_order}，{cfg.adposition}置词",
              payload={"order": cfg.syntax_order, "adposition": cfg.adposition})
    # 语料生成器需要的功能助词与融合组合一次性预建：
    # 否则导出阶段会懒创建词条/语素，破坏验证快照与导出档案的一致性。
    _prebuild_generation_assets(world, lang)
    return lang, onto


# 生成器可能用到的功能助词（语法基础设施，不参与随机消亡）
_FUNCTION_PARTICLES = ("and", "be", "if", "not", "q", "rel", "then",
                       "who", "what")


def _prebuild_generation_assets(world: World, lang: LanguageState) -> None:
    from .morphology import ensure_fusional_combo
    from .syntax import get_particle
    for gloss in _FUNCTION_PARTICLES:
        get_particle(world, lang, gloss)
    if lang.morph.mtype != "fusional":
        return
    verb_sets = []
    for person in ("1", "2", "3"):
        verb_sets.append({"TENSE": "PRES", "MOOD": "IND", "PERSON": person})
        verb_sets.append({"TENSE": "PRES", "MOOD": "IND", "PERSON": person,
                          "NUMBER": "PLUR"})
    verb_sets.append({"TENSE": "PRES", "MOOD": "IMP", "PERSON": "2"})
    noun_sets = [{"NUMBER": "PLUR"}, {"CASE": "ACC"},
                 {"NUMBER": "PLUR", "CASE": "ACC"}]
    adj_sets = [{"DEGREE": "POS"}]
    for cats in verb_sets:
        ensure_fusional_combo(world, lang, "VERB", cats)
    for cats in noun_sets:
        ensure_fusional_combo(world, lang, "NOUN", cats)
    for cats in adj_sets:
        ensure_fusional_combo(world, lang, "ADJ", cats)


def get_copula_mid(world: World, lang: LanguageState):
    from .syntax import get_particle
    lex = get_particle(world, lang, "be")
    return lex.root_mid


def run_simulation(seed: int = 1, years: Optional[int] = None,
                   spec_text: Optional[str] = None,
                   outdir: Optional[str] = None,
                   progress=None, dialect: Optional[DialectEngine] = None):
    """一次完整模拟。返回 World。"""
    spec = load_program(spec_text)
    if spec.errors:
        raise ValueError("DSL 错误：\n" + "\n".join(spec.errors[:20]))
    cfg = make_config(seed, spec, years)
    world = World(cfg)
    lang, onto = bootstrap(world, spec)
    evo = EvolutionEngine(world, spec, cfg, onto)
    evo.seed_rules(lang)
    dia = dialect if dialect is not None else DialectEngine(world, cfg)
    evo.dialect_engine = dia
    evo.run(cfg.years, progress=progress)
    # 自动验证 + 语料回读
    from .verify import verify_world
    rep = verify_world(world)
    world.checkpoints["verify"] = rep.summary()
    rt = roundtrip_check(world, lang, n=80)
    world.checkpoints["roundtrip"] = {"ok": rt["ok"], "fail": rt["fail"],
                                      "reasons": rt["reasons"]}
    if outdir:
        from .exporters import export_all
        export_all(world, outdir, years_total=cfg.years)
        rep.save(os.path.join(outdir, "verification.json"))
    return world
