# PROJECT BABEL

**Autonomous Formal Language Evolution Engine**  
自主形式化语言演化引擎

PROJECT BABEL 的目标是实现一个确定性、可复现、可验证的语言生成与历史演化软件。核心模拟不得依赖大型语言模型、网络服务或外部智能代理。

> **状态：早期研发。** 本仓库当前是架构与内核起步阶段。文档中的规划能力不代表已有实现；路线图会跟随代码和测试的真实状态更新。

## 当前能力

当前版本包含强类型音素/概念/词条对象、种子驱动初始化、上下文音变、摘要化快照、来源事件、显式事件调度器和可执行的 DSL 0.1 子集。DSL 中的形态类型、后缀声明与基本语序目前只进入快照；完整形态/句法引擎、完整历史回滚、自动创新/扩散模型、方言和档案导出仍未实现。详见 [路线图](docs/ROADMAP.md)。

## 原则

- 相同输入、规则版本、模拟时间和随机种子必须得到相同输出。
- 语言特征不能无来源地产生；变更以可重放的结构化事件记录。
- 词形须由结构化音段组成，不能只做不透明的字符串替换。
- 模块通过显式类型与接口协作，校验失败必须可见。
- LLM 仅可作为开发期可选工具，不是运行时依赖。

## 快速开始

要求 Python 3.11 或更高版本。当前核心仅使用 Python 标准库。

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
pytest
```

当前 API 可按显式规则推进逻辑时间：

```python
from babel import PlannedSoundChange, SoundChange, generate_language, simulate

language = generate_language(seed=42)
segments = [phoneme.symbol for phoneme in language.phonemes]
plan = [PlannedSoundChange(1_000, SoundChange("demo-shift", segments[0], segments[1]))]
result = simulate(language, plan, until_year=100_000)
print(result.final_state.state_id)
```

目前调度器只执行调用者提供的音变，不会自主发明创新；同一逻辑年份暂只允许一个规则。示例见 [`examples/bootstrap.py`](examples/bootstrap.py)。项目不应对尚未实现的能力提供虚假成功输出。

## 文档

- [系统架构](docs/ARCHITECTURE.md)
- [研究基础与设计影响](docs/RESEARCH-FOUNDATION.md)
- [实现路线图与验收门槛](docs/ROADMAP.md)
- [Babel DSL 规范草案](docs/DSL-SPEC.md)
- [ADR-0001：可复现性与历史记录](docs/adr/0001-reproducibility-and-provenance.md)

## 许可与状态

项目尚未选择开源许可证；在许可决策记录前，仓库保持私有。所有导出格式和数据兼容策略将在稳定接口形成后定义。
