#!/usr/bin/env python3
"""复核本作品在任意输出目录上的产物，逐项给出「裸模型常见做法 / 本产物证据 / 判定」。

同一个脚本也能跑在基础 Agent 的输出目录上，因此对照是可复算的产物级对照。
用法：python scripts/ab_audit.py --output <输出目录> [--input <案例输入目录>]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import evidence  # noqa: E402

FAMILY = "template"

if __name__ == "__main__":
    raise SystemExit(evidence.main(["--family", FAMILY] + sys.argv[1:]))
