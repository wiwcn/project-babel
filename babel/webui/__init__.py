"""PROJECT BABEL — 自包含网页查看器。

读取一个已仿真的 World，构建查看数据并渲染为单个 HTML 文件：
原生 HTML/CSS/JS、内嵌 JSON、零外部资源、离线可用。
覆盖词汇、句子（含逐词对照）与语法概览。
"""
from __future__ import annotations

import json
import os

from ..core import World

_HERE = os.path.dirname(os.path.abspath(__file__))
_TEMPLATE_PATH = os.path.join(_HERE, "template.html")
_ERAS = ("proto", "ancient", "middle", "modern")


# ---------------------------------------------------------------- 数据构建

def _sentences_of(world: World, lg, years_total: int) -> list[dict]:
    """按时代顺序展开语料；已消亡语言没有语料。"""
    if lg.died is not None:
        return []
    from ..corpus import generate_corpus

    corpus = generate_corpus(world, lg, years_total)
    out: list[dict] = []
    for era in _ERAS:
        for u in corpus.get(era, []):
            d = u.to_dict()
            d["era"] = era
            out.append(d)
    return out


def _language_view(world: World, lg, years_total: int) -> dict:
    from ..exporters import _lex_dict
    from ..gloss_zh import zh_gloss

    affixes = []
    for key in sorted(lg.morph.affixes):
        mid = lg.morph.affixes[key]
        m = lg.morphemes.get(mid)
        if m is None or not m.form:
            continue
        affixes.append({"key": key, "form": "".join(m.form), "gloss": m.gloss})
    words = []
    for leid in sorted(lg.lexemes):
        wd = _lex_dict(world, lg, leid)
        c = world.concepts.get(wd["concept_id"])
        wd["concept_zh"] = zh_gloss(c.gloss) if c else ""
        words.append(wd)
    return {
        "lang_id": lg.lang_id,
        "name": lg.name,
        "parent_id": lg.parent_id,
        "level": lg.variety_level,
        "born": lg.born,
        "died": lg.died,
        "stress": lg.stress,
        "syllable": lg.syllable.describe(),
        "phonemes": {pid: {"kind": ph.kind}
                     for pid, ph in sorted(lg.phonemes.items())},
        "morph": {
            "type": lg.morph.mtype,
            "order": lg.morph.order,
            "fusion": round(lg.morph.fusion, 2),
            "slot_order": {k: list(v) for k, v in sorted(lg.morph.slot_order.items())},
        },
        "affixes": affixes,
        "syntax": {
            "order": "".join(lg.syntax.order),
            "adposition": lg.syntax.adposition,
            "adj_noun": lg.syntax.adj_noun,
            "gen_noun": lg.syntax.gen_noun,
            "question": lg.syntax.question,
            "negation": lg.syntax.negation,
            "fixed_order": bool(lg.syntax.fixed_order),
        },
        "innovations": len(lg.innovations),
        "words": words,
        "sentences": _sentences_of(world, lg, years_total),
    }


def build_viewer_data(world: World, years_total: int | None = None) -> dict:
    """把 World 投影为查看器所需的纯 JSON 数据（不修改世界状态）。"""
    from ..gloss_zh import EN_ZH
    years = int(years_total if years_total is not None else world.year)
    return {
        "meta": {
            "seed": world.seed,
            "years": years,
            "world_name": getattr(world.config, "world_name", "Proto-Babel"),
            "generator": "PROJECT BABEL v0.1",
            "product": "巴别印刷所 · PROJECT BABEL 语言档案",
        },
        "verification": world.checkpoints.get("verify"),
        "roundtrip": world.checkpoints.get("roundtrip"),
        "glossary": dict(EN_ZH),
        "languages": [_language_view(world, world.languages[lid], years)
                      for lid in sorted(world.languages)],
    }


# ---------------------------------------------------------------- 渲染 / 导出

def render_viewer_html(data: dict) -> str:
    """将数据注入模板，返回完整 HTML。JSON 中的 </ 被转义以免提前闭合脚本标签。"""
    with open(_TEMPLATE_PATH, "r", encoding="utf-8") as f:
        tpl = f.read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"),
                         default=str).replace("</", "<\\/")
    marker = "__BABEL_DATA_JSON__"
    if marker not in tpl:
        raise RuntimeError("模板缺少数据注入点")
    return tpl.replace(marker, payload)


def export_viewer(world: World, path: str, years_total: int | None = None) -> str:
    """导出单个自包含 HTML 查看器，返回写入路径。"""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    html = render_viewer_html(build_viewer_data(world, years_total))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
