# DSL 规范（PROJECT BABEL 规则描述语言）

行敏感文本格式，`#` 之后为注释。顶层为 `LANGUAGE <名称> { ... }`，块内为
`KEY: VALUE` 或嵌套块。字符串可加双引号（不得跨行）。

## 完整示例

```
LANGUAGE Proto-A {
    PHONOLOGY {
        CONSONANTS: p t k m n s        # 缺省 AUTO = 由种子程序化生成
        VOWELS: a i u
        SYLLABLE: (C)V(C)
        STRESS: initial                 # initial|final|penultimate
        TONE: false
    }
    MORPHOLOGY {
        TYPE: AGGLUTINATIVE             # ISOLATING|AGGLUTINATIVE|FUSIONAL|POLYSYNTHETIC
        ORDER: SUFFIX                   # SUFFIX|PREFIX
        AFFIX NOUN NUMBER=PLURAL: -na
        AFFIX VERB TENSE=PAST: -ta
    }
    SYNTAX {
        ORDER: SOV                      # SOV|SVO|VSO|VOS|OVS|OSV
        ADPOSITION: POST                # PRE|POST
        ADJ_NOUN: N-ADJ                 # ADJ-N|N-ADJ
        GEN_NOUN: N-GEN
        QUESTION: PARTICLE              # PARTICLE|INVERT
        NEGATION: PRE                   # PRE|POST
    }
    EVOLUTION {
        PHONO_RATE: 1.0
        SOUND_CHANGE {
            TARGET: p   REPLACEMENT: f
            LEFT: ""    RIGHT: #
            PROB: 0.4   ACTIVE: 0-2000   PRIORITY: 10
        }
        SEMANTIC_SHIFT { FROM: stone  TO: tool  TYPE: METAPHOR }
    }
    DIALECT {
        ENABLED: true  GROUPS: 3  SPLIT_THRESHOLD: 5  CONTACT: 0.5
    }
    SIMULATION { YEARS: 100000  SEED: 7 }
}
```

## 块与键

### PHONOLOGY
| 键 | 取值 | 说明 |
|---|---|---|
| `CONSONANTS` | 音素符号序列 / `AUTO` | 缺省由种子生成 |
| `VOWELS` | 同上 | 同上 |
| `SYLLABLE` | `(C)V(C)` 形式 | 合法音节模板 |
| `STRESS` | `initial`/`final`/`penultimate` | 重音位置 |
| `TONE` | `true`/`false` | 是否声调语言 |

### MORPHOLOGY
| 键 | 取值 |
|---|---|
| `TYPE` | `ISOLATING` / `AGGLUTINATIVE` / `FUSIONAL` / `POLYSYNTHETIC` |
| `ORDER` | `SUFFIX` / `PREFIX` |
| `AFFIX <POS> <CAT=VAL,…>: <形式>` | 例：`AFFIX NOUN NUMBER=PLURAL: -na` |

### SYNTAX
| 键 | 取值 |
|---|---|
| `ORDER` | `SOV` / `SVO` / `VSO` / `VOS` / `OVS` / `OSV` |
| `ADPOSITION` | `PRE` / `POST` |
| `ADJ_NOUN` | `ADJ-N` / `N-ADJ` |
| `GEN_NOUN` | `N-GEN` / `GEN-N` |
| `QUESTION` | `PARTICLE` / `INVERT` |
| `NEGATION` | `PRE` / `POST` |

### EVOLUTION
| 键 / 块 | 说明 |
|---|---|
| `PHONO_RATE` | 音变总体速率（数值） |
| `SOUND_CHANGE { TARGET REPLACEMENT LEFT RIGHT PROB ACTIVE PRIORITY }` | 音变规则；环境 `LEFT/RIGHT` 支持具体音素、词界 `#`、特征类（如 `[+voice]`）；`ACTIVE` 为 `起-止` 年窗口；`PROB` 为概率 |
| `SEMANTIC_SHIFT { FROM TO TYPE }` | 语义演变；`TYPE` ∈ `METAPHOR`/`METONYMY`/… |

### DIALECT
| 键 | 说明 |
|---|---|
| `ENABLED` | 是否启用方言分化 |
| `GROUPS` | 期望方言群数（软目标） |
| `SPLIT_THRESHOLD` | 分裂阈值参数 |
| `CONTACT` | 方言间接触/借词强度 |

### SIMULATION
| 键 | 说明 |
|---|---|
| `YEARS` | 模拟时长（默认由 `--years` 覆盖） |
| `SEED` | 种子（默认由 `--seed` 覆盖） |

## 校验规则

加载时（`babel.dsl.load_program`）执行：

1. **必填项**：`LANGUAGE` 名称非空；数值键可解析。
2. **枚举**：形态类型、语序、附置词方向等必须在允许集合内。
3. **数值范围**：`PROB ∈ [0,1]`、`PHONO_RATE > 0`、`YEARS > 0` 等。
4. **未知键警告**：不在上表的键产生 warning（不阻断）。
5. **音变冲突检测**：`TARGET`+`LEFT`+`RIGHT` 相同的规则视为冲突；
   `PRIORITY` 高者在冲突中胜出；部分重叠给 warning。
6. **DSL 错误**：语法/类型错误抛 `DSLSyntaxError` / `DSLValidationError`（行号定位）。
