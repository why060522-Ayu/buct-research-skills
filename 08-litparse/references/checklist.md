# 交付前验收清单（对齐四问）

> 逐条勾；勾不上就写进 `uncertainty`，不要静默放过。

1. [ ] 每个块有 page + block_id，能取坐标的给了 bbox。
2. [ ] 页眉页脚页码水印全部进 `furniture`，正文无混入。
3. [ ] 双栏/跨栏/跨页块已标记，阅读顺序与目视抽检一致。
4. [ ] 图注表注独立成块，脚注归页。
5. [ ] 表格有行列数与合并信息，单元格逐字保留。
6. [ ] 公式上下标与希腊字母未丢失，未解析的标了 `formula_unparsed`。
7. [ ] `quality` 给出 char_ratio 与至少两页抽检结论。
8. [ ] 读不出区域标了 `unreadable/occluded/no_text_layer` 且给区域。
