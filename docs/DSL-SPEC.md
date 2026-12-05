# Babel DSL 规范草案

**状态：草案 0.1，尚未由实现验证。** 本文件定义迭代方向，解析器只可声称支持其实际覆盖的子集。

## 目标

DSL 是结构化规则语言，不是自由文本提示。解析后得到类型化 AST；只有静态检查通过的 AST 才能进入模拟。源文件必须包含显式语言 ID 和 DSL 版本。未知语句、未知字段、重复键和未声明单位均为错误，不允许静默忽略。

## 词法约定

关键字大小写不敏感；标识符、ID 和字面量大小写保留。`#` 到行末为注释。空白与换行不影响语义。字符串使用双引号和 JSON 转义。概率使用十进制数，范围为 `[0,1]`，内部将由版本化规则量化为整数阈值。逻辑时间单位为“年”，除非语句定义其他单位。

## 规范化示例

```text
LANGUAGE Proto-A VERSION 0.1

PHONOLOGY {
  CONSONANTS: p t k m n s
  VOWELS: a i u
  SYLLABLE: (C)V
}

MORPHOLOGY {
  TYPE: AGGLUTINATIVE
  PLURAL: suffix "na"
}

SYNTAX {
  ORDER: SOV
}

EVOLUTION {
  RULE sound-fronting PRIORITY 10 FROM 0 TO 10000 {
    SOUND_CHANGE p -> f / _ i
    PROBABILITY 1.0
  }
}
```

字符串字面量是拼写/音段词法符号，不会绕过音系词法器。若 `p` 不在指定库存中，规则必须产生类型错误或明确的无效规则诊断。

## 语法骨架（EBNF）

```ebnf
file          = language, declaration* ;
language      = "LANGUAGE", identifier, "VERSION", version ;
declaration   = phonology | morphology | syntax | evolution ;
phonology     = "PHONOLOGY", "{", phonology_item*, "}" ;
morphology    = "MORPHOLOGY", "{", morphology_item*, "}" ;
syntax        = "SYNTAX", "{", syntax_item*, "}" ;
evolution    = "EVOLUTION", "{", rule_block*, "}" ;
rule_block    = "RULE", identifier, priority?, interval?, "{", rule_item*, "}" ;
priority      = "PRIORITY", integer ;
interval      = "FROM", integer, "TO", integer ;
rule_item     = sound_change | probability | semantic_shift ;
sound_change  = "SOUND_CHANGE", segment, "->", segment, "/", context ;
context       = context_atom*, "_", context_atom* ;
probability   = "PROBABILITY", decimal ;
```

本 EBNF 省略了列表、注释、形态与语法条目等细节。完整语法将在第一版解析器实现后同步收敛，不能用此骨架宣称已覆盖所有附件需求。

## 静态类型与约束

- 所有音变的输入/输出必须是已声明音段或在显式规则作用域内引入的音段。
- 规则优先级与规则 ID 必须能构成确定总序；相同键冲突时拒绝运行。
- 起止时间为非负整数且 `FROM <= TO`。
- 规则条件引用必须解析到当前库存的结构化特征；未知特征为错误。
- 词素与形态规则必须引用存在的词类/范畴。
- 模块间触发关系必须有声明的输入事件类型及有效时间范围。
- 解析、类型检查、静态冲突检查和运行期前提验证分别报告阶段、源码位置与错误码。

## 版本兼容

每个 AST 和规则集携带 DSL 版本。新版本不得改变已有版本的解释；迁移需显式工具及测试。规范化 AST 序列化与摘要规则也必须版本化。
