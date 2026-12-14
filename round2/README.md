# 第二轮作品集（北化分站赛 p2）

十个可本地运行的科研 Agent Skill，每题一个目录，直接 `python scripts/run_case.py --input <case 目录> --output <输出目录>` 即可产出结果。
图层与数据层作品只写 SVG/PNG/TIFF/PDF 到输出目录，提交包内只保留文本源码。

| 目录 | 题目 | 一句话 |
|---|---|---|
| D1-data-clean | 科研数据清洗与处理 | 哨兵值语义区分、近似重复按真实主键去重、单位可逆换算、报告数字单源 |
| D2-data-stats | 统计分析与结果解读 | 先正态性再选检验，效应量与置信区间同源输出 |
| D3-data-viz | 科研数据可视化 | 按数据结构选图并记录被否方案，300dpi PNG + SVG 双出 |
| D4-data-multistep | 科研多步骤数据分析 Skill | 清洗→统计→图→报告一条链路，steps.jsonl 记录每步 |
| F1-fig-series | 系列图素材与风格统一 | 只改表现属性，几何指纹前后一致作为未动数据的证据 |
| F2-fig-text | 文字修正与中英双语排版 | SVG 文本节点改写、双语堆叠、按字宽降号但留字号阶梯 |
| F3-fig-export | 规范导出与文件检查 | 按配置导出 TIFF/PDF/EPS 并回读测量，preflight 逐项判定 |
| P1-ppt-paper | 论文转学术 PPT | 段落抽取→页纲→模板套版→越界/溢出自检 |
| P2-ppt-edit | 学术 PPT 生成与编辑 | 指令定位单页编辑，逐版留档 + 前后审计对照 |
| P3-ppt-template | 学术 PPT 模板与格式适配 | 枚举模板版式、记录使用映射、检查字号阶梯一致 |

每个目录含 `SKILL.md`（触发与调用）、`SUBMISSION.md`（好任务/好作品/好效果）、`scripts/`、`lib/`、`examples/minimal-example.md`。
