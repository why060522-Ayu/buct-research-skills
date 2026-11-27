# LaTeX 编译规则详表

## 1 报错分类与根因（编译得通）

| 报错 | 常见根因 | 定位与修法 |
|---|---|---|
| `Undefined control sequence` | 缺宏包或命令拼错 | 查 `\cmd` 所属宏包，补 `\usepackage`；拼错则改源码 |
| `Missing $ inserted` | 正文出现 `_ ^ & %` 未转义或数学模式外用了数学符号 | 转义 `\_ \& \%`，或补 `$...$` |
| `File ... not found` | 图/bib/类文件缺失或路径错 | 核对 `\graphicspath`、文件名大小写、`.bib` 路径 |
| `Too many }` / `Missing }` | 环境嵌套或宏参数括号不配对 | 用编辑器括号匹配定位；分段注释法二分定位 |
| `! Package biblatex Error` | `biber` 未跑或 `.bcf` 过期 | 按 `pdflatex→biber→pdflatex×2` 顺序重跑 |
| `Overfull \hbox` | 表格/公式/长单词超宽 | 改 `tabularx`、`\resizebox`、`\sloppy`；不是 error 但影响版式 |
| 编译卡住无输出 | 死循环宏或等待输入 | 加 `-interaction=nonstopmode`，查 `\read`/交互宏 |

定位策略：先看第一条 error 的 `l.NN`，修完重跑再看下一条；成批出现的 `Undefined control sequence` 往往是同一个缺宏包。

## 2 模板必填项清单（改得对）

摘要字数上限、关键词数量、作者与单位格式（上标编号）、通讯作者标记、章节顺序（部分模板强制 Results and Discussion 合并）、图表题注位置与格式、致谢位置、利益冲突声明、数据可用性声明、基金资助、附录与补充材料挂接、参考文献样式。

## 3 引用闭环（编得顺）

- `\cite` 键与 `.bib` 键一一对应；未定义引用在 `.log` 里表现为 `Citation 'x' undefined`。
- 数字型样式用 `unsrt`/`ieeetr`/`natbib(numbers)`；作者年用 `apalike`/`biblatex-author-year`。样式变更后必须重跑 biber。
- 重复条目：同一 DOI 的多条合并；预印本与正式版保留正式版。
- 交叉引用：`\label` 命名规范（`fig:xxx`、`tab:xxx`、`sec:xxx`），避免重名；`\ref` 结果与正文叙述一致。

## 4 复现要素（复现得了）

发行版与版本（`TeX Live 2023`、`MiKTeX 24.x`）、引擎（pdflatex/xelatex/lualatex）、bib 工具（bibtex/biber）、关键宏包版本（`siunitx`、`booktabs`、`biblatex`）、字体（中文字体名）、命令序列、期望产物指标（页数/图数/表数/文献数）。

## 5 交付结构（交得可用）

```
main.tex            # 入口，可独立编译
preamble.tex        # 宏包与自定义命令集中
sections/*.tex      # 分章
refs.bib
figures/
Makefile 或 build.sh
```

禁止：把 PDF 当唯一交付；把大段导言区塞进各章；用 `\input` 指向不存在的文件。
