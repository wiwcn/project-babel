# Babel DSL 规范 0.1

**状态：** 有限可执行子集已实现；本规范不代表未来 DSL 全部能力。实现入口为 `babel.dsl.parse_dsl`。解析器遇到未知字段或语句会失败关闭。

## 文件结构

UTF-8 文本由一个 `LANGUAGE` 声明和 `PHONOLOGY`、`MORPHOLOGY`、`SYNTAX` 必需块组成。`EVOLUTION` 块可选。每个块单独起行并以 `}` 结束；注释从 `#` 开始直到行尾。v0.1 不支持字符串中的字面 `#`。

```text
LANGUAGE Proto-A VERSION 0.1

PHONOLOGY {
  CONSONANTS: p t k f m n s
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
  RULE p-to-f PRIORITY 10 AT 1000 {
    SOUND_CHANGE p -> f / _ i
    PROBABILITY 1/2
  }
}
```

```python
from babel import parse_dsl, simulate

definition = parse_dsl(open("examples/proto_a.babel", encoding="utf-8").read())
initial_state = definition.instantiate(seed=42)
result = simulate(initial_state, definition.compile_plan(), until_year=10_000)
```

`AT` 是事件实际应用的逻辑年份，必须大于初始状态年代。当前每个年份最多安排一条规则。规则优先级记录在类型化规则中；因同年规则暂不支持，优先级不会重排不同年份事件。

## v0.1 支持范围

音系库存目前使用内置音段目录，辅音为 `p t k f m n s l w`，元音为 `a e i o u`。目录中的每个音段都有版本化特征。音节模板限定为 `(C)V`、`CV` 或 `V`。形态类型限定为 agglutinative、fusional、analytic、polysynthetic、isolating；词序限定为 SOV、SVO、VSO、VOS、OVS、OSV。复数后缀是带引号的字符串，当前只接受由库存中的单字符音段组成的后缀。

音变规则形式为 `SOUND_CHANGE target -> replacement / left _ right`。左右环境是与目标相邻的音段序列；空侧写为空，例如 `p -> f / _ i` 表示在紧邻的 `i` 前改变。目标、输出和环境都必须引用当前声明的库存；音变不能在该语句中凭空引入音位。省略概率时默认 `1/1`，也可用整数分数或十进制数表示 `[0,1]` 内的概率。

类型化定义可用 `instantiate(seed)` 生成确定性初始状态，并用 `compile_plan()` 转成当前调度器可执行的规则计划。词汇仍由内核固定的基础概念集初始化；DSL 声明的后缀、形态类型和语序会进入语言快照，但目前尚未有完整形态或句法生成器来应用这些配置。

## 校验行为

解析器检查唯一且位置正确的语言声明、必需块、重复块/字段/规则 ID、概率范围、重复模拟年份、已知音段、可用模板和合法语序。语法错误带有源码行号和稳定错误码。部分跨字段语义错误当前使用文件级行号，待 DSL 语法稳定后再收紧到具体声明位置。

相同输入和 DSL 版本会产生等价类型化定义。执行还需要显式随机种子和截止年份；种子、规则版本和输入状态 ID 应与模拟结果一起保存。

## 尚未实现

v0.1 尚不支持语义变化、借词、概率扩散、规则作用域与继承、条件分支、同年多事件、规则冲突静态分析、规则禁用/版本迁移、时间区间及自定义音段特征定义。复数后缀也尚未作为形态规则施加到词项上。不得把这些能力记录为已完成。
