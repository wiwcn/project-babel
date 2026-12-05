"""PROJECT BABEL — 导出器。

产出独立可使用的完整语言档案：JSON / SQLite / CSV / Markdown / HTML。
不依赖 BABEL 软件本身即可阅读。
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3

from .core import World, canonical_json
from .dialect import phylogeny, tree_distance, common_ancestor
from .history import HistoryLog
from .morphology import inflect


# ---------------------------------------------------------------- 工具

def _gloss(world: World, cid: str) -> str:
    c = world.concepts.get(cid)
    return c.gloss if c else "?"


def _lang_name(world: World, lid: str) -> str:
    lg = world.languages.get(lid)
    return lg.name if lg else lid


def _ensure(outdir: str):
    os.makedirs(outdir, exist_ok=True)


def _era_of(year: int, total: int) -> str:
    if total <= 0:
        return "modern"
    r = year / total
    return ("proto" if r < 0.05 else "ancient" if r < 0.4 else
            "middle" if r < 0.8 else "modern")


# ---------------------------------------------------------------- JSON

def export_json(world: World, path: str) -> None:
    hist = HistoryLog(world)
    data = {
        "meta": {"seed": world.seed, "years": world.year,
                 "generator": "PROJECT BABEL v0.1", "config": vars(world.config)},
        "integrity": {"events": len(world.events),
                      "chain_problems": len(hist.verify_chain())},
        "verification": world.checkpoints.get("verify"),
        "roundtrip": world.checkpoints.get("roundtrip"),
        "concepts": [vars(c) for c in sorted(world.concepts.values(), key=lambda x: x.cid)],
        "phylogeny": phylogeny(world),
        "languages": [_lang_dict(world, k) for k in sorted(world.languages)],
        "events": [vars(e) for e in world.events],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)


def _lang_dict(world: World, lid: str) -> dict:
    lg = world.languages[lid]
    return {
        "lang_id": lg.lang_id, "name": lg.name, "parent_id": lg.parent_id,
        "level": lg.variety_level, "born": lg.born, "died": lg.died,
        "stress": lg.stress,
        "syllable": lg.syllable.describe(),
        "phonemes": {p: {"feats": ph.feats, "kind": ph.kind}
                     for p, ph in sorted(lg.phonemes.items())},
        "morphemes": {m: {"form": "".join(mo.form), "gloss": mo.gloss,
                          "type": mo.mtype, "cats": mo.cats, "born": mo.born,
                          "etymon": mo.etymon}
                      for m, mo in sorted(lg.morphemes.items())},
        "morphology": {"type": lg.morph.mtype, "order": lg.morph.order,
                       "fusion": lg.morph.fusion,
                       "affixes": dict(sorted(lg.morph.affixes.items())),
                       "slot_order": dict(lg.morph.slot_order)},
        "syntax": {"order": "".join(lg.syntax.order),
                   "adposition": lg.syntax.adposition,
                   "adj_noun": lg.syntax.adj_noun, "gen_noun": lg.syntax.gen_noun,
                   "question": lg.syntax.question, "negation": lg.syntax.negation,
                   "fixed_order": lg.syntax.fixed_order},
        "innovations": lg.innovations[:50],
        "lexemes": [_lex_dict(world, lg, k) for k in sorted(lg.lexemes)],
    }


def _lex_dict(world: World, lg, lid: str) -> dict:
    lex = lg.lexemes[lid]
    return {
        "lid": lid, "form": lex.surface(), "pos": lex.pos,
        "concept_id": lex.concept_id,
        "concept": _gloss(world, lex.concept_id),
        "senses": [{"concept": _gloss(world, s.concept_id), "from": s.year_from,
                    "event": s.event_id, "note": s.note} for s in lex.senses],
        "etymon": lex.etymon, "deriv_from": lex.deriv_from,
        "source_lang": lex.source_lang,
        "born": lex.born, "died": lex.died,
        "forms": [{"form": "".join(wf.segments), "from": wf.year_from,
                   "to": wf.year_to, "origin": wf.origin} for wf in lex.forms],
        "transitivity": lex.transitivity, "animacy": lex.animacy,
        "register": lex.register, "freq": lex.freq,
        "irregular": lex.irregular,
    }


# ---------------------------------------------------------------- SQLite

def export_sqlite(world: World, path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE languages (lang_id TEXT PRIMARY KEY, name TEXT, parent_id TEXT,
        level TEXT, born INT, died INT, stress TEXT, syllable TEXT,
        morph_type TEXT, morph_order TEXT, syn_order TEXT);
    CREATE TABLE phonemes (lang_id TEXT, pid TEXT, kind TEXT, feats TEXT);
    CREATE TABLE concepts (cid TEXT PRIMARY KEY, gloss TEXT, domain TEXT,
        ckind TEXT, parents TEXT, antonyms TEXT);
    CREATE TABLE lexemes (lid TEXT, lang_id TEXT, form TEXT, pos TEXT,
        concept TEXT, etymon TEXT, deriv_from TEXT, source_lang TEXT,
        born INT, died INT, register TEXT, freq REAL,
        PRIMARY KEY (lang_id, lid));
    CREATE TABLE senses (lid TEXT, concept TEXT, year_from INT, note TEXT);
    CREATE TABLE word_forms (fid TEXT, lid TEXT, form TEXT, year_from INT,
        year_to INT, origin TEXT);
    CREATE TABLE morphemes (mid TEXT, lang_id TEXT, form TEXT,
        gloss TEXT, mtype TEXT, cats TEXT, PRIMARY KEY (lang_id, mid));
    CREATE TABLE events (eid TEXT PRIMARY KEY, year INT, etype TEXT, lang TEXT,
        summary TEXT, payload TEXT, rule TEXT, hash TEXT);
    CREATE TABLE documents (doc_id TEXT, lang_id TEXT, era TEXT, kind TEXT,
        year INT, text TEXT, gloss TEXT);
    """)
    cur.execute("INSERT INTO meta VALUES ('seed',?)", (str(world.seed),))
    cur.execute("INSERT INTO meta VALUES ('years',?)", (str(world.year),))
    cur.execute("INSERT INTO meta VALUES ('generator','PROJECT BABEL v0.1')")
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        cur.execute("INSERT INTO languages VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (lid, lg.name, lg.parent_id, lg.variety_level, lg.born, lg.died,
                     lg.stress, lg.syllable.describe(), lg.morph.mtype,
                     lg.morph.order, "".join(lg.syntax.order)))
        for pid, ph in sorted(lg.phonemes.items()):
            cur.execute("INSERT INTO phonemes VALUES (?,?,?,?)",
                        (lid, pid, ph.kind, canonical_json(ph.feats)))
        for mid, m in sorted(lg.morphemes.items()):
            cur.execute("INSERT INTO morphemes VALUES (?,?,?,?,?,?)",
                        (mid, lid, "".join(m.form), m.gloss, m.mtype,
                         canonical_json(m.cats)))
    for cid in sorted(world.concepts):
        c = world.concepts[cid]
        cur.execute("INSERT INTO concepts VALUES (?,?,?,?,?,?)",
                    (cid, c.gloss, c.domain, c.ckind,
                     ",".join(c.parents), ",".join(c.antonyms)))
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        for leid in sorted(lg.lexemes):
            lex = lg.lexemes[leid]
            cur.execute("INSERT INTO lexemes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (leid, lid, lex.surface(), lex.pos,
                         _gloss(world, lex.concept_id), lex.etymon,
                         lex.deriv_from, lex.source_lang, lex.born, lex.died,
                         lex.register, lex.freq))
            for s in lex.senses:
                cur.execute("INSERT INTO senses VALUES (?,?,?,?)",
                            (leid, _gloss(world, s.concept_id), s.year_from, s.note))
            for wf in lex.forms:
                cur.execute("INSERT INTO word_forms VALUES (?,?,?,?,?,?)",
                            (wf.fid, leid, "".join(wf.segments), wf.year_from,
                             wf.year_to, wf.origin))
    for e in world.events:
        cur.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?)",
                    (e.eid, e.year, e.etype, e.lang, e.summary,
                     canonical_json(e.payload), e.rule, e.hash))
    _dump_documents(world, cur, lambda *a: None)
    con.commit()
    con.close()


def _dump_documents(world: World, cur, _unused) -> None:
    from .corpus import generate_corpus
    total = world.year or 1
    doc_id = 0
    cache = {}
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        if lg.died is not None:
            continue
        corpus = cache.setdefault(lid, generate_corpus(world, lg, total))
        for era in sorted(corpus):
            for u in corpus[era]:
                doc_id += 1
                if cur is not None:
                    cur.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?)",
                                (f"doc{doc_id:05d}", lid, era, u.kind, u.year,
                                 u.text, u.gloss))


# ---------------------------------------------------------------- CSV

def export_csv(world: World, path: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lang", "language", "lid", "form", "pos", "concept", "etymon",
                    "deriv_from", "source_lang", "born", "died", "register",
                    "n_senses", "n_forms"])
        for lid in sorted(world.languages):
            lg = world.languages[lid]
            for leid in sorted(lg.lexemes):
                lex = lg.lexemes[leid]
                w.writerow([lid, lg.name, leid, lex.surface(), lex.pos,
                            _gloss(world, lex.concept_id), lex.etymon or "",
                            lex.deriv_from or "", lex.source_lang or "",
                            lex.born, lex.died or "", lex.register,
                            len(lex.senses), len(lex.forms)])


# ---------------------------------------------------------------- Markdown

def export_markdown(world: World, outdir: str, years_total: int) -> None:
    _grammar(world, outdir, years_total)
    _dictionary(world, outdir)
    _dictionary_indices(world, outdir)
    _corpus_md(world, outdir, years_total)
    _history_md(world, outdir, years_total)


def _grammar(world: World, outdir: str, years_total: int) -> None:
    lines = ["# 语法书（自动生成）", ""]
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        lines += [f"# {lg.name}（{lid}）", "",
                  f"- 谱系：{'根语言' if lg.parent_id is None else '派生于 ' + _lang_name(world, lg.parent_id)}；"
                  f"诞生 {lg.born} 年" + (f"，消亡 {lg.died} 年" if lg.died else "（存续）"),
                  f"- 形态类型：{lg.morph.mtype}（{lg.morph.order}置，融合度 {lg.morph.fusion:.2f}）",
                  f"- 基本语序：{''.join(lg.syntax.order)}"
                  f"{'（已固定化）' if lg.syntax.fixed_order else ''}",
                  f"- 附置词：{lg.syntax.adposition}；形容词-名词：{lg.syntax.adj_noun}；"
                  f"领属-名词：{lg.syntax.gen_noun}",
                  f"- 疑问策略：{lg.syntax.question}；否定位置：{lg.syntax.negation}", ""]
        lines += ["## 音系", "",
                  f"- 音节结构：`{lg.syllable.describe()}`；重音：{lg.stress}", "",
                  "| 音素 | 类别 | 特征(+) |", "|---|---|---|"]
        for pid, ph in sorted(lg.phonemes.items()):
            pos = " ".join(k for k, v in sorted(ph.feats.items()) if v == "+")
            lines.append(f"| {pid} | {ph.kind} | {pos} |")
        lines += ["", "## 音变史", ""]
        rules = {}
        for e in world.events:
            if e.etype == "phonology.rule_new" and e.lang == lid:
                rules[e.payload.get("rid")] = e.summary
        if rules:
            for rid in sorted(rules):
                cnt = sum(1 for e in world.events
                          if e.etype == "phonology.change" and e.rule == rid)
                lines.append(f"- {rules[rid]}（影响 {cnt} 词形）")
        else:
            lines.append("- （无记录的音变规则产生事件）")
        lines += ["", "## 形态范例", ""]
        noun = next((l for l in sorted(lg.lexemes.values(), key=lambda x: x.lid)
                     if l.died is None and l.pos == "NOUN"), None)
        verb = next((l for l in sorted(lg.lexemes.values(), key=lambda x: x.lid)
                     if l.died is None and l.pos == "VERB"), None)
        for label, lex, combos in (
                ("名词", noun, [{"NUMBER": "PLUR"}, {"CASE": "ACC"}, {"CASE": "GEN"}]),
                ("动词", verb, [{"TENSE": "PAST"}, {"MOOD": "IMP", "PERSON": "2"},
                                {"ASPECT": "PFV"}])):
            if lex is None:
                continue
            lines.append(f"**{label}** {_gloss(world, lex.concept_id)}（词根 "
                         f"{''.join(lg.morphemes[lex.root_mid].form)}）")
            for combo in combos:
                r = inflect(world, lg, lex, combo)
                if r:
                    segs, ana = r
                    lines.append(f"- {'+'.join(f'{k}={v}' for k, v in sorted(combo.items()))}"
                                 f" → `{''.join(segs)}`")
            lines.append("")
        lines += ["## 句法范例", ""]
        from .syntax import gen_declarative, gen_interrogative, gen_negative
        for label, fn in (("陈述", gen_declarative), ("疑问", gen_interrogative),
                          ("否定", gen_negative)):
            toks = fn(world, lg)
            if toks:
                lines.append(f"- {label}：`{' '.join(t.text for t in toks)}`"
                             f"（{' '.join(t.gloss for t in toks)}）")
        lines.append("")
    with open(os.path.join(outdir, "GRAMMAR.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _dictionary(world: World, outdir: str) -> None:
    # 词源锚点 → 各语言形式（方言变体）
    by_etymon: dict[str, list[tuple[str, str]]] = {}
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        for leid in sorted(lg.lexemes):
            lex = lg.lexemes[leid]
            if lex.etymon and lex.died is None:
                by_etymon.setdefault(lex.etymon, []).append((lg.name, lex.surface()))
    lines = ["# 词典（自动生成）", ""]
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        lines += [f"# {lg.name}", "",
                  "| 词形 | 词性 | 概念 | 义项史 | 词源 | 方言变体 | 时期 |",
                  "|---|---|---|---|---|---|---|"]
        for leid in sorted(lg.lexemes):
            lex = lg.lexemes[leid]
            senses = " → ".join(
                f"{_gloss(world, s.concept_id)}({s.year_from})" for s in lex.senses)
            src = ""
            if lex.deriv_from:
                base = lg.lexemes.get(lex.deriv_from)
                src = f"派生自 {base.surface()}" if base else "派生"
            elif lex.source_lang:
                src = f"借自 {lex.source_lang}"
            elif lex.etymon and lex.etymon.startswith("E"):
                src = f"原始词根 {lex.etymon}"
            var = ""
            if lex.etymon in by_etymon and len(by_etymon[lex.etymon]) > 1:
                var = "；".join(f"{n}:{f}" for n, f in by_etymon[lex.etymon][:4])
            period = f"{lex.born}–{lex.died if lex.died else '今'}"
            lines.append(f"| {lex.surface()} | {lex.pos} | {_gloss(world, lex.concept_id)} "
                         f"| {senses} | {src} | {var} | {period} |")
        lines.append("")
    with open(os.path.join(outdir, "DICTIONARY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ---------------------------------------------------------------- 双向词典

def _dictionary_rows(world: World):
    """概念 id -> 各语言词条（形式, 词性, 消亡年）。"""
    langs = sorted(world.languages)
    by_concept: dict[str, dict[str, list[tuple[str, str, object]]]] = {}
    for lid in langs:
        lg = world.languages[lid]
        for leid in sorted(lg.lexemes):
            lex = lg.lexemes[leid]
            cell = (lex.surface(), lex.pos, lex.died)
            by_concept.setdefault(lex.concept_id, {}).setdefault(lid, []).append(cell)
    return langs, by_concept


def _write_dictionary_index(world: World, outdir: str, zh_first: bool) -> None:
    from .gloss_zh import zh_gloss, zh_sort_key

    langs, by_concept = _dictionary_rows(world)
    names = [world.languages[lid].name +
             ("（亡）" if world.languages[lid].died is not None else "")
             for lid in langs]
    concepts = sorted(
        world.concepts.values(),
        key=(lambda c: zh_sort_key(zh_gloss(c.gloss))) if zh_first
        else (lambda c: (c.gloss.lower(), c.cid)))

    if zh_first:
        title = "# 中-生成语词典"
        intro = ["按中文词义排序（GB2312 编码序，近似拼音序）。每行给出该概念在各语言中的",
                 "当前形式。`†` 表示该词已消亡；`—` 表示该语言无对应词；派生复合词按",
                 "构词法组合释义。", ""]
        header = "| 中文 | English | 词性 | " + " | ".join(names) + " |"
    else:
        title = "# 英-生成语词典"
        intro = ["按英文词义排序。每行给出该概念在各语言中的当前形式。`†` 表示该词",
                 "已消亡；`—` 表示该语言无对应词；派生复合词保留英文构词形式。", ""]
        header = "| English | 中文 | 词性 | " + " | ".join(names) + " |"

    def cell(cid: str, lid: str) -> str:
        items = by_concept.get(cid, {}).get(lid, [])
        if not items:
            return "—"
        return "、".join(f + ("†" if died is not None else "")
                          for f, _, died in items)

    lines = [title, ""] + intro + [header,
             "|" + "---|" * (len(names) + 3)]
    for c in concepts:
        en, zh = c.gloss, zh_gloss(c.gloss)
        poses = sorted({p for lid in langs
                        for _, p, _ in by_concept.get(c.cid, {}).get(lid, [])})
        pos = "/".join(poses) if poses else "—"
        cells = " | ".join(cell(c.cid, lid) for lid in langs)
        if zh_first:
            lines.append(f"| {zh} | {en} | {pos} | {cells} |")
        else:
            lines.append(f"| {en} | {zh} | {pos} | {cells} |")
    fname = "DICTIONARY_ZH.md" if zh_first else "DICTIONARY_EN.md"
    with open(os.path.join(outdir, fname), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _dictionary_indices(world: World, outdir: str) -> None:
    _write_dictionary_index(world, outdir, zh_first=False)
    _write_dictionary_index(world, outdir, zh_first=True)


def _corpus_md(world: World, outdir: str, years_total: int) -> None:
    from .corpus import generate_corpus
    lines = ["# 语料与文献（自动生成，可被系统自身解析）", ""]
    for lid in sorted(world.languages):
        lg = world.languages[lid]
        if lg.died is not None:
            continue
        lines += [f"# {lg.name}", ""]
        corpus = generate_corpus(world, lg, years_total)
        for era in ("proto", "ancient", "middle", "modern"):
            items = corpus.get(era, [])
            if not items:
                continue
            lines += [f"## {era} 期（约 {int(years_total * {'proto': 0.0, 'ancient': 0.25, 'middle': 0.55, 'modern': 0.9}[era])} 年）", ""]
            for u in items:
                lines.append(f"- 【{u.kind}】`{u.text}`")
                lines.append(f"  - 注记：{u.gloss}")
            lines.append("")
    with open(os.path.join(outdir, "CORPUS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _history_md(world: World, outdir: str, years_total: int) -> None:
    lines = ["# 演化历史报告（自动生成）", "",
             f"- 种子：{world.seed}；模拟时长：{years_total} 年；事件总数：{len(world.events)}",
             f"- 概念总数：{len(world.concepts)}", ""]
    lines += ["## 语言谱系", "",
              "| 语言 | 层级 | 母语言 | 诞生 | 消亡 | 区别创新数 |", "|---|---|---|---|---|---|"]
    for row in phylogeny(world):
        anc = row["ancestor_name"] or "—"
        lines.append(f"| {row['name']} | {row['level']} | {anc} | {row['born']} | "
                     f"{row['died'] or '存续'} | {row['innovations']} |")
    lines += ["", "## 主要事件时间线", ""]
    bucket = max(1, years_total // 30)
    counts: dict[tuple[int, str], int] = {}
    for e in world.events:
        key = (e.year // bucket, e.etype.split(".")[0])
        counts[key] = counts.get(key, 0) + 1
    etypes = sorted({k[1] for k in counts})
    header = "| 时段 | " + " | ".join(etypes) + " |"
    lines += [header, "|" + "---|" * (len(etypes) + 1)]
    for b in sorted({k[0] for k in counts}):
        row = [str(b * bucket)]
        for t in etypes:
            row.append(str(counts.get((b, t), 0)))
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", "## 关键节点", ""]
    key_types = ("dialect.split", "dialect.extinction", "syntax.coupling",
                 "morphology.grammaticalization", "integrity.ok")
    for e in world.events:
        if e.etype in key_types:
            lines.append(f"- {e.year} 年 [{e.etype}] {e.summary}")
    with open(os.path.join(outdir, "HISTORY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ---------------------------------------------------------------- HTML

def export_html(world: World, path: str, years_total: int) -> None:
    """单页可交互查看器（自包含 HTML，内嵌数据）。"""
    from .webui import export_viewer

    export_viewer(world, path, years_total)


# ---------------------------------------------------------------- 汇总

def export_all(world: World, outdir: str, years_total: int) -> None:
    _ensure(outdir)
    export_json(world, os.path.join(outdir, "language_profile.json"))
    export_sqlite(world, os.path.join(outdir, "babel.db"))
    export_csv(world, os.path.join(outdir, "lexicon.csv"))
    export_markdown(world, outdir, years_total)
    export_html(world, os.path.join(outdir, "index.html"), years_total)
    index = ["# PROJECT BABEL 语言档案", "",
             f"- 种子：{world.seed}　模拟：{years_total} 年",
             f"- 语言/方言：{len(world.languages)}　事件：{len(world.events)}",
             "", "## 文件", "",
             "- `language_profile.json` — 全量机器可读档案（含全部事件）",
             "- `babel.db` — SQLite 数据库（languages/lexemes/senses/events/documents 等）",
             "- `lexicon.csv` — 词典表",
             "- `GRAMMAR.md` / `DICTIONARY.md` / `CORPUS.md` / `HISTORY.md` — 语法书/词典/语料/历史报告",
             "- `DICTIONARY_EN.md` / `DICTIONARY_ZH.md` — 英→生成语 / 中→生成语双向词典",
             "- `index.html` — 单页可交互查看器（词汇 / 句料翻译 / 语法谱系 / 造句工坊 / 点击生成新语言，中英词义检索，离线可用）",
             "- `verification.json` — 形式化验证结果", ""]
    with open(os.path.join(outdir, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(index))
