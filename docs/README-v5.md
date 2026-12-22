# 交接包 ·「千里江山 · 新年题跋」H5（v5）

**给接手的人 / AI：先读 `HANDOFF_PROMPT.md`（交接提示词），再动任何文件。**

## 包内文件

```
千里江山_新年题跋_交接包/
├── HANDOFF_PROMPT.md          ★ 交接提示词：项目规则、红线、代码地图、Api 契约、现状、技术债、下一步
├── README.md                  本文件（速查）
├── site/                      ★ 当前交付主体（两个文件必须同目录部署）
│   ├── index.html             单文件 H5（HTML+CSS+JS，约 98 KB，无外部依赖）
│   └── bg.webp                唯一底图 4096×1462（A 图，q90，818 KB）
└── reference/                 只读参考
    ├── candidates/            v5 底图的候选与提示词
    │   ├── A-expand-4096x1462.jpg          ← 最终选用的 A 图
    │   ├── B-remaster-4096x1410.jpg        （未选：重绘修复）
    │   ├── B2-remaster-2.6sunburst-4096x1408.jpg（未选：sunburst 重绘）
    │   ├── compare-full-old-vs-new.jpg / compare-detail-old-vs-new.jpg
    │   ├── compare-2.6std-vs-sunburst-full.jpg / -pagoda.jpg / -bridge.jpg
    │   └── prompt-A-outpaint.txt / prompt-B-remaster.txt
    ├── backup-v4/             上一版（2172×724 底图，容量 37 条/段）可运行备份，可回滚
    │   ├── index.html
    │   ├── bg.webp
    │   └── bg-source-104865.png
    └── legacy/                最初起点的微信小程序「圣诞树留言箱」（已废弃，仅存档，勿参考其逻辑）
        └── miniprogram-origin-圣诞树留言箱.zip
```

## 30 秒速览

- 是什么：2027 元旦线上留言长卷 H5。写一句新年愿 → 变成卷上一件山水之物（舟 / 松 / 亭 / 碑 / 题跋），满 72 条自动接续纸；零点金色潮汐；卷尾落款「二〇二七元旦 · 新元启卷，万象入画」+「待春回」隐印；春节（2027-02-06）云雾散开露出双鹿。
- 技术：原生 HTML/CSS/JS + Canvas 2D，单文件 + 外链 `bg.webp`，无框架、无外链资源、无构建。
- 数据：`Api` 五方法（`list / create / praise / stamps / addStamp`），当前 localStorage 模拟，**接后端只换这五个方法内部**。
- 状态：v5 前端稳定版，Playwright 全流程回归通过；**最大缺口 = 无后端（各人各卷）+ 无内容审核**。
- 本地跑：`cd site && python3.11 -m http.server 8099 --bind 127.0.0.1` → `http://127.0.0.1:8099/index.html`（手机 390×844 视口）。
