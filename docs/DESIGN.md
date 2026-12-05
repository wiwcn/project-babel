# PROJECT BABEL 设计文档

本文档描述引擎的架构与关键设计决策。DSL 语法详见 [DSL-SPEC.md](DSL-SPEC.md)。

## 1. 设计目标

- **脱离 LLM**：核心运行时零网络、零外部服务、零隐式随机状态。LLM 仅可出现在开发期。
- **确定性**：全流程只有单一显式的 `random.Random(seed)`；相同输入必然字节级复现。
- **可验证**：终态通过机器化验收检查；语料可生成→解析回读。
- **可追溯**：每次语言结构变化都是带 ID 的事件，哈希链相连，可重放、可审计。
- **长时程**：多尺度事件驱动，支持数万至数十万年级模拟而不退化。

## 2. 模块分层

```
cli.py            命令行入口（seed/years/spec/worlds/out）
engine.py         编排：种子→配置→自举→主循环→验证→导出
dsl.py            规则描述语言：词法/语法/校验/冲突检测
core.py           强类型数据模型 + World 容器 + 事件日志接口
history.py        追加式事件日志（SHA-256 哈希链，按年/语言/类型查询）
phonology.py      音素库存、音节结构、合法性判定、音变匹配与应用、音变提议
lexicon.py        概念层 Ontology、词根生成、派生构词、借词
morphology.py     形态类型参数化、词缀/融合/语法化、不规则、形态侵蚀
syntax.py         六种基本语序、NP/VP 参数化、疑问/否定/祈使/复合句生成
semantics.py      上下位/反义/隐喻链接；词义扩大/缩小/迁移/贬褒化等
evolution.py      多尺度事件调度（音变 40y / 词汇 10y / 语义 35y / 形态 160y / 句法 420y …）
dialect.py        方言分化（深拷贝 + 独立演化）、接触、灭绝、谱系树
corpus.py         程序化句子生成 + 自研解析器（回读验证）
verify.py         终态全量内部一致性检查（验收项机器化）
exporters.py      JSON / SQLite / CSV / Markdown / HTML 导出
gloss_zh.py       中英词义映射（静态表 + 派生组合）
webui/            自包含查看器（模板 + 数据投影 + 渲染导出）
```

## 3. 数据模型（core.py）

- `Phoneme`（符号/特征/kind）、`SyllableStructure`（describe/合法性）。
- `Morpheme`（形式语段、词类、范畴 cats、词源锚点、出生年）。
- `Lexeme`（词根语素、义项 senses、词形史 forms、派生来源、借出来源、存亡）。
- `WordForm`（语段序列 + 生效区间 + 起源事件 ID）——词形史是一等公民。
- `Concept`（cid、英文 gloss、domain、ckind、父概念、反义词）。
- `LanguageState`（音系、形态、句法、词库、语素库、创新列表、生卒年）。
- `World`（种子、配置、全部语言、概念、事件、节点 ID 分配器、检查点）。
- `Event`（eid、年份、类型、语言、摘要、payload、prev_hash/hash）。

## 4. 确定性与历史链

- `World.rng = random.Random(seed)` 是唯一熵源；所有子系统经 `world.rng` 取随机。
- 事件追加即计算 `hash = SHA256(prev_hash + eid + year + etype + payload)`；
  任何历史篡改都会破坏链（见 `tests/test_simulation.py`）。
- 快照/回滚：按年保存摘要化快照，可回滚任意年并分叉（验收要求）。

## 5. 多尺度事件驱动（evolution.py）

不同子系统按各自周期触发，避免逐年全量更新：音变 40 年、词汇 10 年、语义 35 年、
形态 160 年、句法 420 年、新音变提议 700 年。长时程下事件密度自适应，保证数十万年
仍有连续、不重复的历史。

## 6. 方言与谱系（dialect.py）

- 分化：语言按时间概率分裂为子方言（深拷贝状态后独立演化），`parent_id` 记谱系。
- 接触：分裂语言间可发生借词（`source_lang` 字段）。
- 灭绝：长期无演化且规模低下的方言死亡（`died`），词条标注 †。
- 谱系工具：`phylogeny()` / `tree_distance()` / `common_ancestor()`。

## 7. 导出（exporters.py）与查看器（webui/）

- 档案产物相互独立：JSON / SQLite / CSV / Markdown / HTML 均可脱离本软件阅读。
- 双向词典：`DICTIONARY_EN.md`（英→生成语，英文字序）与 `DICTIONARY_ZH.md`
  （中→生成语，GB2312 编码序近似拼音序）；中文词义来自 `gloss_zh.py` 的
  静态表 + 与构词法一一对应的派生组合规则。
- 查看器：单文件 HTML，数据以内嵌 JSON 注入（`</` 转义防注入）；五个视图 +
  内置确定性迷你生成器（同一子种子必得同一结果，供移动端现场体验）。

## 8. 验证（verify.py / corpus.py）

终态检查：概念覆盖完整性、词形结构合法、事件引用完整、谱系无环、
语料逐条「生成 → 解析回读」通过。`verification.json` 记录结论；
`--strict` 在存在 error 时返回非零退出码。

## 9. 目录与产物

见仓库根 README「项目结构」。示范档案在 `artifacts/demo/`（种子 8 / 20000 年）。
