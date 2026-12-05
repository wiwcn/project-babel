"""PROJECT BABEL — 命令行入口。

用法：
  python -m babel --seed 7 --years 10000 --out artifacts/run7
  python -m babel --seed 7 --years 100000 --spec mylang.dsl --worlds 100 --out multiverse
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from .engine import run_simulation


def _progress(y: int, total: int) -> None:
    pct = int(100 * y / max(1, total))
    print(f"  … {y}/{total} 年（{pct}%）", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="babel", description="PROJECT BABEL — 自主形式化语言演化引擎")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--years", type=int, default=10000)
    ap.add_argument("--spec", type=str, default=None, help="DSL 规则文件路径")
    ap.add_argument("--out", type=str, default=None, help="产出目录")
    ap.add_argument("--worlds", type=int, default=1,
                    help="平行宇宙数量：相同初始条件 × N 个种子")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="验证存在 error 级发现时以非零码退出")
    args = ap.parse_args(argv)

    spec_text = None
    if args.spec:
        with open(args.spec, "r", encoding="utf-8") as f:
            spec_text = f.read()

    base_out = args.out or os.path.join("artifacts", f"seed{args.seed}-y{args.years}")
    t0 = time.time()
    summaries = []
    n = max(1, args.worlds)
    for i in range(n):
        seed = args.seed + i
        outdir = base_out if n == 1 else os.path.join(base_out, f"world{i:03d}-seed{seed}")
        if not args.quiet:
            print(f"[世界 {i + 1}/{n}] seed={seed} years={args.years}")
        prog = None if args.quiet else _progress
        try:
            world = run_simulation(seed=seed, years=args.years,
                                   spec_text=spec_text, outdir=outdir,
                                   progress=prog)
        except ValueError as e:
            print(f"输入错误：{e}", file=sys.stderr)
            return 2
        v = world.checkpoints.get("verify", {})
        rt = world.checkpoints.get("roundtrip", {})
        summaries.append({
            "seed": seed, "outdir": outdir,
            "languages": len(world.languages),
            "alive": sum(1 for l in world.languages.values() if l.died is None),
            "events": len(world.events),
            "concepts": len(world.concepts),
            "lexemes": sum(len(l.lexemes) for l in world.languages.values()),
            "errors": v.get("errors"), "warnings": v.get("warnings"),
            "roundtrip_ok": rt.get("ok"), "roundtrip_fail": rt.get("fail"),
        })
        if not args.quiet:
            s = summaries[-1]
            print(f"  完成：{s['languages']} 种语言，{s['events']} 事件，"
                  f"验证 error={s['errors']} warning={s['warnings']}，"
                  f"语料回读 {s['roundtrip_ok']}/{s['roundtrip_ok'] + s['roundtrip_fail']}")
    dt = time.time() - t0
    print(f"\n总计 {dt:.1f}s。汇总：")
    print(json.dumps(summaries, ensure_ascii=False, indent=1))
    if args.strict and any((s["errors"] or 0) > 0 for s in summaries):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
