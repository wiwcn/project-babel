# PROJECT BABEL · 巴别印刷所

**自主形式化语言演化引擎** —— 确定性、可复现、可验证，完全不依赖大语言模型与网络服务。
只需一个随机种子（或一份 DSL 初始规则）与模拟时长，即可演化出内部一致、历史连续、可追溯的完整语言：音系、形态、句法、语义、词汇、词源、方言、谱系、语料、语法书、词典与历史报告。

![引擎](https://img.shields.io/badge/engine-deterministic-gold) ![deps](https://img.shields.io/badge/deps-zero-brightgreen) ![offline](https://img.shields.io/badge/offline-yes-blue) ![license](https://img.shields.io/badge/license-MIT-green)

---

## 它能做什么

给定 `--seed 8 --years 20000`，数十秒内产出一座完整「语言档案馆」：

| 产物 | 说明 |
|---|---|
| `language_profile.json` / `babel.db` / `lexicon.csv` | 全量机器可读档案（概念、谱系、词条、词形史、全部演化事件） |
| `GRAMMAR.md` / `DICTIONARY.md` | 分语言语法书与逐词条词典（含词形史、义项史） |
| `DICTIONARY_EN.md` / `DICTIONARY_ZH.md` | **英→生成语 / 中→生成语双向词典**（按英文 / GB2312 拼音序） |
| `CORPUS.md` / `HISTORY.md` | 分时代语料与谱系/事件统计 |
| `index.html` | **自包含交互查看器**（离线单文件，见下） |
| `verification.json` | 形式化验证结论 |

### 网页查看器（index.html）

原生 HTML/CSS/JS、零外部资源、`file://` 直接打开，也可作安卓 APK 的数据页：

- **01 词汇档案** —— 中英词义检索、词性/存亡过滤、词条抽屉（词形史、义项史、跨语言同概念词）
- **02 句料与翻译** —— 分时代语料卡片，逐词对照与范畴标注、中文直译
- **03 语法与谱系** —— 音系表、形态词缀、句法参数、谱系树
- **04 造句工坊** —— 用该语言真实词汇与句法实时组句（支持否定/疑问），附中文直译
- **05 生成一门语言** —— 内置确定性迷你引擎，点一下凭种子现场生成新语言并加入档案

### 安卓 APK

`android/` 内是完整 WebView 壳工程与一条构建脚本（aapt2 → javac → d8 → zipalign → apksigner，无需 Gradle）。
推送 `v*` 标签即由 GitHub Actions 自动构建签名 APK 并挂到 Release。详见 [android/README.md](android/README.md)。

---

## 快速开始

仅需 Python ≥ 3.11（**纯标准库，零第三方依赖**）：

```bash
python3 -m babel --seed 8 --years 20000 --out artifacts/demo   # 生成完整档案（约 10 秒量级）
open artifacts/demo/index.html                                 # 打开查看器
```

十万年、一百个平行宇宙：

```bash
python3 -m babel --seed 7 --years 100000 --worlds 100 --out artifacts/multiverse
```

使用自定义 DSL 初始规则（音系/形态/句法/演化/方言/模拟时长）：

```bash
python3 -m babel --spec examples/basic.dsl --out artifacts/custom
```

## 安装与测试

```bash
python3 -m pip install -e '.[dev]'   # 可选；引擎本身零依赖
python3 -m unittest discover -s tests   # 36 项测试
```

## DSL 规则

`examples/` 内置三份示例；完整规范见 [docs/DSL-SPEC.md](docs/DSL-SPEC.md)：

```
LANGUAGE Proto-A {
    PHONOLOGY { CONSONANTS: p t k m n s   VOWELS: a i u   SYLLABLE: (C)V(C)   STRESS: initial }
    MORPHOLOGY { TYPE: AGGLUTINATIVE   ORDER: SUFFIX   AFFIX NOUN NUMBER=PLURAL: -na }
    SYNTAX { ORDER: SOV   ADPOSITION: POST   QUESTION: PARTICLE   NEGATION: PRE }
    EVOLUTION { SOUND_CHANGE { TARGET: p  REPLACEMENT: f  RIGHT: _i  PROB: 0.4 } }
    DIALECT { ENABLED: true GROUPS: 3 SPLIT_THRESHOLD: 5 }
    SIMULATION { YEARS: 100000 SEED: 7 }
}
```

DSL 支持：必填项/枚举/数值范围校验、未知键警告、音变规则冲突检测（同 TARGET+环境视为冲突，PRIORITY 高者优先）、
条件环境（`_i`/`_f`/`V_` 等）、概率、时间窗口（`ACTIVE: 0-2000`）、模块继承。

## 确定性与验证

- 全流程只有**一个** `random.Random(seed)`；任何输入（种子/DSL/时长）必然得到字节级相同的产出。
- 每次语言变化都有带 ID、SHA-256 哈希链的事件记录，可回放、可审计。
- 内置验证器检查：概念覆盖、词形结构、事件引用完整性、语料生成→解析回读（roundtrip）等。

## 项目结构

```
babel/            引擎内核（core/dsl/phonology/lexicon/morphology/syntax/corpus/
                  evolution/history/dialect/verify/exporters/gloss_zh/webui）
tests/            36 项单元与集成测试
examples/         DSL 示例
artifacts/demo/   种子 8 / 20000 年的完整示范档案（含查看器与双向词典）
android/          APK 工程 + 手工构建脚本 + GitHub Actions workflow
docs/             DESIGN.md（架构）· DSL-SPEC.md（规范）
```

## 许可

[MIT](LICENSE) © 2026 PROJECT BABEL contributors。引擎、档案、查看器与 APK 均在此许可下发布。
