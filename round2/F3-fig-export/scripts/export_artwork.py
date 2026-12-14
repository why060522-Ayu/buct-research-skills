#!/usr/bin/env python3
"""export_artwork.py <要求.json> <作图脚本.py> <输出目录>

按配置文件导出图稿，并对写出的文件逐项实测，生成 preflight.json。
"""
from __future__ import annotations

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))

from figexport import run  # noqa: E402


def main() -> int:
    if len(sys.argv) < 4:
        print("usage: export_artwork.py <requirements.json> <figure_script.py> <output_dir>")
        return 2
    cfg_path, script_path, outdir = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
    try:
        res = run(cfg_path, script_path, outdir)
    except Exception:
        traceback.print_exc()
        os.makedirs(outdir, exist_ok=True)
        json.dump({"file": None, "items": [], "all_pass": False,
                   "error": traceback.format_exc()[-600:]},
                  open(os.path.join(outdir, "preflight.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        return 1
    pf = res["preflight"]
    print(json.dumps({"file": os.path.basename(res["file"]), "all_pass": pf["all_pass"],
                      "failed": [i["item"] for i in pf["items"] if not i["pass"]]},
                     ensure_ascii=False))
    return 0 if pf["all_pass"] else 0


if __name__ == "__main__":
    sys.exit(main())
