# writing-loop

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![Engine: Apache 2.0](https://img.shields.io/badge/Engine-Apache%202.0-green.svg)](./engine/LICENSE)
[![Agent Skills](https://img.shields.io/badge/Spec-Anthropic%20%26%20OpenAI%20Skills-111827.svg)](#即装即用兼容-anthropic-openai-与-antigravity-技能规范)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](#即装即用兼容-anthropic-openai-与-antigravity-技能规范)

中文文学笔锋锻造与语感质检技能包（v3.1）。遵循 **Anthropic Agent Skills**（`SKILL.md`）、**OpenAI Codex / ChatGPT Skills**（`SKILL.md` + `agents/openai.yaml`）与 **Antigravity** 技能规范，克隆或一键安装即可直接使用。

没有 AI 病灶只算及格，写出活人的呼吸、陌生化意象与真实文学家的笔锋才叫好文章。v3.1 经先秦至当代 24 篇真实名家经典与 6 类非文学标杆实证校准，确立**双轨分治引擎**：创作锻造轨以 **13 类场景 × 8 系笔锋正交矩阵**、立意破壳与「四刀精修」打磨文采声韵；人稿守卫轨以场景自适应扫描、汉语语感声韵遥测、本地 RoBERTa 分段检测与 146 维 Burrows Delta 个人画像做精准微创与包络核对。

## 核心特性

- **双轨分治消除指令冲突**：彻底拆开「创作锻造轨（代笔/共创，放手做四刀文学精修）」与「人稿守卫轨（编辑/陪跑，严守微创保护真人低分）」，既不拿消毒柜闷死文采，也不拿大改毁掉真人原稿的统计底盘。
- **13 场景 × 8 笔锋正交矩阵**：告别全员掉瓷茶缸与熄灯锁门的单一冷硬模板。`kickoff.py` 覆盖白描叙事、文学散文、非虚构特稿、修仙玄幻、硬核科幻、杂文随笔、学术驳论、管理汇报、机关公文、影视短剧、口播脚本、品牌演讲与冷面幽默 13 类场景，可与冷峭白描、冲淡烟火、浓墨奇喻、沉郁思辨、疏朗古意、谐谑反讽、浓烈史诗、锋刃实务 8 系笔锋自由组合；每系均附可执行力学、差异化节奏呼吸配额、走火入魔红线、高下微观切片与立意破壳清单。
- **跨世代扫描与场景自适应**：`scan.py` 扩展至 38 条词句规则与 3 条段落规则，新增拦截隐身翻案腔（`看似/表面上看…实则…`）、伪文学散文腔（`空气仿佛凝固`、`嘴角勾起一抹苦笑`、`成了…的注脚`）、自媒体分析镜头（`把时间线拉长`、`底层逻辑`）、粗体标签清单、软骨病对冲堆叠与括号吐槽插入语；启用 `--scene` 后与 `kickoff.py` 52 个体裁别名 100% 同步校准，公文/学术豁免条款列表、口播/剧本豁免短句成段、文学收紧伪散文腔。支持文件路径、`--text` 与 `-` 管道 stdin 直读。
- **24 篇古今经典校准的汉语语感遥测（`--craft`）**：对司马迁至汪曾祺、史铁生、阿城、王小波等 24 篇经典实测达成规则层 **0 / 24 零误报**。毫秒级输出叙述层「的」字密度与局部过密句、四字格三连打（自动豁免老舍式同头排比）、句尾三连撞韵、惰性弱词撞车（放行名家大方复现的核心名词与母题）、汉语活虚词密度、缺 5–12 字独立短句落锤预警、文学场景 MTLD 炫词提示、三段问题热区与塑料人名提示。
- **146 维语气虚词画像与无缝兼容**：`style_profile.py` 扩充 22 枚带神情的汉语语气情态虚词（`倒、偏、竟、罢了、终究、原是、大抵` 等），动态按画像 `features` 向量化实现旧版 124 维画像无缝兼容与增量升级，并在短主题查询下自动切换为「词法重合 + 中心锚点」混合检索。
- **跨平台稳健与本地隐私推理**：全套脚本自动展开 `~` 用户路径并原生支持 `.txt`、`.md`、`.docx` 与带首字节 UTF-8 BOM 文本；`install.py` 原地升级自动保留已下载权重；内嵌晓语中文 RoBERTa 引擎全程本地 CPU 去重凑批推理，不联网上传一字。

## 古今经典实证刻度（为什么不止步于正则）

| 语料群落（实测均值） | 句均字数 | 短句(≤12字) | 分句链(逗/句) | 的/百字 | 活虚词/千字 | MTLD 词汇丰富度 |
|---|---:|---:|---:|---:|---:|---:|
| 古代经典（司马迁至曹雪芹，8 篇） | 18.3 | 28.6% | 2.13 | 0.10 | 18.4 | 119.8 |
| 民国现代（鲁迅至萧红，9 篇） | 29.8 | 14.2% | 2.80 | 4.65 | 10.4 | 87.8 |
| 现当代经典（汪曾祺至余华，7 篇） | 34.5 | 6.4%–23.5% | 2.72 | 3.64 | 5.8 | 113.0 |
| 裸 AI 常见病态 | 29.9 | 13.8% | 1.92 | 5.06–6.99 | 0.0 | 214.3（炫词过载） |

实测揭示三条中文写作铁律：真名家核心实词大方复现（MTLD 仅 62–113），AI 却因同义词焦虑与「写满强迫症」飙至 200 以上；优秀现代汉语每段自然留 1 句 5–12 字短句落锤，同时保持 2.0–3.5 的流水句分句链，每四百字轻飘 2–3 枚活虚词，切忌硬剁碎句或硬塞民国酸腐虚词。

## 即装即用（兼容 Anthropic、OpenAI 与 Antigravity 技能规范）

### 方式一：直接克隆入技能目录（零配置即用）

```bash
# Claude Code / Anthropic Agent Skills
git clone https://github.com/faruheaisha/writing-loop.git ~/.claude/skills/writing-loop

# OpenAI Codex / Agent Skills
git clone https://github.com/faruheaisha/writing-loop.git ~/.codex/skills/writing-loop

# Antigravity 全局技能目录
git clone https://github.com/faruheaisha/writing-loop.git ~/.gemini/config/skills/writing-loop
```

### 方式二：运行一键安装器（自动探测、原地升级保权重并跑全量自测）

```bash
git clone https://github.com/faruheaisha/writing-loop.git
cd writing-loop
python install.py
```

安装脚本自动探测 `~/.workbuddy/skills`、`~/.claude/skills`、`~/.agents/skills`、`~/.codex/skills` 与 `~/.gemini/config/skills`，仅将纯净运行时文件部署为单技能 `writing-loop`（内含 `engine/`，消除双技能碰撞，升级时自动保全已有离线权重）。

```bash
python install.py --target ~/.gemini/config/skills --no-weights   # 离线部署至指定目录
python install.py --standalone-engine                             # 可选：额外暴露同级独立检测子技能
python install.py --uninstall                                     # 干净卸载
```

## 命令行速查（全命令支持 `.txt` / `.md` / `.docx` 与 `~` 路径展开）

```bash
# 1. 开局组装：查看 13 场景 × 8 笔锋目录，或一令组装开局坐标、节奏配额、高下切片与个人样例
python scripts/kickoff.py --list
python scripts/kickoff.py "深秋旧菜场" --scene 文学散文 --style 冲淡烟火 --words 1800
python scripts/kickoff.py "豪门散席夜" --scene 白描叙事 --style 浓墨奇喻 --profile self
python scripts/kickoff.py "探讨技术官僚与基层损耗" --scene 杂文随笔 --style 谐谑反讽

# 2. 场景自适应扫描 + 汉语语感声韵遥测 + 首句大纲（零依赖，毫秒级，支持 '-' 读 stdin）
python scripts/scan.py 稿件.md --scene 文学散文 --craft --outline
python scripts/scan.py --text "直接传入短稿正文做快速自检" --craft
cat 稿件.md | python scripts/scan.py - --scene 文学散文 --craft

# 3. 重度全闭环：一次跑完场景扫描、语感遥测、400字分段检测、改写守卫与个人包络核对
python scripts/loop.py 稿件.md --scene 杂文随笔 --craft --target 0.10 --baseline 旧稿.md

# 4. 个人文风画像（146 维含汉语语气虚词 + 整句滚动窗口）
python scripts/style_profile.py build ~/文档/我的旧稿/ --name self
python scripts/style_profile.py card --name self
python scripts/style_profile.py drift 新稿.docx --name self
python scripts/style_profile.py check 新稿.docx --name self --json

# 5. 全量回归与规范自测（179 项零依赖断言）
python tests/run_tests.py -v
```

若启用本地 RoBERTa 分段检测，需安装 CPU 推理依赖并拉取一次权重。

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install transformers
python engine/scripts/download.py             # 默认拉取 int4 (60.2MB)；可选 --bits 8 或 --bits 32
```

## 目录架构

```text
writing-loop/
├── SKILL.md                    # 技能主清单（86 行、506B YAML、双轨分治与双端规范）
├── agents/
│   └── openai.yaml             # OpenAI Codex / ChatGPT 技能界面与隐式调用配置
├── scripts/
│   ├── kickoff.py              # 13 场景 × 8 笔锋正交组装器、节奏配额、破壳与高下切片
│   ├── scan.py                 # 场景自适应扫描器（52 别名同步）+ --craft 语感声韵遥测
│   ├── loop.py                 # 一令全闭环驱动器（场景扫描 + 遥测 + 分段检测 + 守卫 + 包络）
│   ├── score_batch.py          # 跨文本滑窗去重与按长分桶批量推理子进程
│   └── style_profile.py        # 146 维 Burrows Delta 画像、旧版兼容与修复版短查询 KATE
├── references/
│   ├── 笔锋谱系.md             # 八系文学笔锋可执行力学、高下切片与走火入魔红线
│   ├── 语感与声韵.md           # 奇偶音步、短句落锤、活虚词、朴素复现刻度与四刀精修
│   ├── 章法与手法.md           # 现代汉语话题链、化定为谓、白描动作、活喻用典与视角潜台词
│   ├── 场景模型.md             # 六维场景定位模型、16 类体裁锚点表与交付前七问
│   ├── 思辨.md                 # 破论点塌缩、正反合、QUD 隐含问题树与学术 15 条硬门禁
│   ├── 语域参数.md             # 六旋钮语域调校、硬约束与笔锋联动
│   ├── 规则-S.md / 规则-AB.md  # 已证伪伪特征清单、跨世代规则与声韵遥测说明
│   ├── 闭环.md                 # 双轨分治边界、滑窗聚合刻度与停止红线
│   └── 合规与责任.md           # 引用溯源、署名边界、法定格式与隐私脱敏
├── engine/                     # 内嵌未修改第三方检测组件（xiaoyu-chinese-ai-detect, Apache-2.0）
├── install.py                  # 单技能安装器（原地升级保权重、自动剥离非运行时开发文件）
└── tests/
    └── run_tests.py            # 179 项零依赖回归、文学零误伤与双端规范校验套件
```

## 物理边界与诚实承诺

1. **不承诺代笔刷低分**：只要句子由大模型生成，即便换成文学笔锋或口语打断腔，在统计检测器下依然呈高概率；真人原稿一旦交由模型改写约三成句子，原有低分同样失效，故真需极低检测分时请走**人稿守卫轨 · 陪跑模式**由作者亲手落笔。
2. **保护短句体裁与正常修辞**：质量守卫在核查 `15` 字句长中位数红线时，自动豁免原本即属短句体裁的口播稿与短剧对白基线，仅拦截改写造成的异常碎句化与实词流失（`<85%`）。
3. **不做作者身份司法鉴定**：个人画像测量的是功能词、语气虚词、标点与句长分箱的表面统计距离（语料满 `5` 篇且累计 `≥3000` 字后方启用包络判定），用于找回个人气口与定位跑调段落，不作真伪鉴证。
4. **阻断字符级作弊**：正文内部夹带零宽或双向隐形控制符时，`loop.py` 以退出码 `3` 直接阻断（文件首字节合法 UTF-8 BOM 自动剥离，绝不冤判）。

## 开源许可与权利说明

本项目主体代码与文档采用保守的强著佐权协议 **GNU General Public License v3.0（`GPL-3.0-only`）**，详见 [`LICENSE`](./LICENSE) 与 [`NOTICE.md`](./NOTICE.md)。

- 禁止闭源商业包壳：任何基于本项目的修改版、衍生技能包或集成软件在分发时，必须保留版权声明并以 `GPL-3.0` 协议完整开源。
- 用户文稿权利独立：你使用本工具创作、检测、润色的任何文章与本地个人文风画像，其全部权利均归你本人所有，不受 `GPL-3.0` 协议约束。
- 内嵌引擎独立授权：`engine/` 目录原样保留自 `fuyi-git/xiaoyu-chinese-ai-detect`，遵循其原有的 [`Apache License 2.0`](./engine/LICENSE)（与 `GPL-3.0` 兼容）。
