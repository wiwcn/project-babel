"""PROJECT BABEL — 历史记录引擎。

事件日志：追加式、带哈希链（prev_hash/hash），可验证未被篡改；
提供按年/语言/类型/实体查询，支撑词源追溯与演化报告。
"""
from __future__ import annotations

import hashlib
import json

from .core import Event, World


class HistoryLog:
    def __init__(self, world: World):
        self.world = world

    # ---- 查询
    def by_type(self, etype: str) -> list[Event]:
        return [e for e in self.world.events if e.etype == etype]

    def by_lang(self, lang_id: str) -> list[Event]:
        return [e for e in self.world.events if e.lang == lang_id]

    def by_year_range(self, a: int, b: int) -> list[Event]:
        return [e for e in self.world.events if a <= e.year <= b]

    def for_entity(self, eid: str) -> list[Event]:
        """引用了某实体 id（词条/音素/语素）的全部事件。"""
        out = []
        for e in self.world.events:
            s = json.dumps(e.payload, ensure_ascii=False, default=str)
            if eid in s:
                out.append(e)
        return out

    def verify_chain(self) -> list[str]:
        """校验哈希链完整性，返回问题列表。"""
        problems = []
        prev = ""
        for e in self.world.events:
            blob = json.dumps([e.eid, e.year, e.etype, e.lang, e.summary,
                               e.payload, e.rule, prev], sort_keys=True,
                              ensure_ascii=False, default=str)
            h = hashlib.sha256(blob.encode("utf-8")).hexdigest()
            if e.prev_hash != prev or e.hash != h:
                problems.append(f"事件 {e.eid}（{e.year} 年）哈希链断裂")
            prev = e.hash
        return problems

    # ---- 溯源
    def etymon_trace(self, lid: str) -> list[Event]:
        """一条词汇的完整词源链（含音变、派生、语义变化）。"""
        w = self.world
        for lang in w.languages.values():
            if lid in lang.lexemes:
                lex = lang.lexemes[lid]
                ev_ids = set()
                for wf in lex.forms:
                    if wf.origin and wf.origin != "proto":
                        ev_ids.add(wf.origin)
                for s in lex.senses:
                    if s.event_id:
                        ev_ids.add(s.event_id)
                for e in w.events:
                    if e.eid in ev_ids or e.payload.get("lid") == lid \
                       or e.payload.get("from_lid") == lid or e.payload.get("to") == lid:
                        ev_ids.add(e.eid)
                return sorted((e for e in w.events if e.eid in ev_ids),
                              key=lambda x: (x.year, x.eid))
        return []
