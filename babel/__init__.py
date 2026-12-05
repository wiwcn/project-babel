"""PROJECT BABEL — 自主形式化语言演化引擎（v0.1）。

零外部依赖、完全确定性：同一 seed + 规则 + 时长必然复现同一结果。
LLM 不参与任何运行时环节。
"""

__version__ = "0.1.0"


def run_simulation(*args, **kwargs):
    from .engine import run_simulation as _run
    return _run(*args, **kwargs)


__all__ = ["run_simulation", "__version__"]
