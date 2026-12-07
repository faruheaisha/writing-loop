#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 faruheaisha
# SPDX-License-Identifier: GPL-3.0-only
"""writing-loop 3.1 全量回归测试套件（179 项断言，零第三方依赖）。

覆盖 18 个验证组：
  A 召回         全部 38 项词句正则规则的正例检出（38 项）
  B 豁免与对抗   引号豁免、未闭合引号防穿透、翻案腔隐身变体与误报边界、七月流火误用（18 项）
  C 段落构式     zero_subj 对正常名词主语句零误报 + 真零主语召回 + 同构分母（9 项）
  D 双门与单峰   破折号双门 + 塑料死喻单处放行 + 生理情绪单峰放行（4 项）
  E 零宽与BOM    多类隐形/双向控制符拦截、真实总命中计数、首字节 BOM 剥离（6 项）
  F 撤销         已证伪特征（句长 CV、被字句、进行+动词）不报错（3 项）
  G 元数据       规则字段完整性、正则可编译、分级合法、依据合法、id 唯一（5 项）
  H 个人画像     通用 vs 个人阈值放宽、白名单合并、引文脱敏与叙述人称纯净度（8 项）
  I 改写守卫     实词召回率地板、±20% 红线、短句体裁豁免、表格免疫 8 字噪声（7 项）
  J 文风与跨格式 特征唯一、句末切片、整句滚动窗口、--json 输出、docx 实体读取（10 项）
  K 管道健壮性   Windows 敏感字节（发/说）无乱码传输、缺引擎优雅返回 JSON（3 项）
  L 开局组装     13 场景 × 8 笔锋正交、别名兼容、三模式红线、个人 DNA 联动（8 项）
  M 零返工定位   正则与段落同构/零主语精确 [行L] 坐标、首句大纲、loop 行号区间（5 项）
  N Markdown免疫 代码块/表格/链接URL遮罩、带序号小标题复读检出（5 项）
  O 双端规范与干货 Anthropic+OpenAI 技能解析规范、干货纯净度、GPLv3、SHA256、纯LF无BOM（15 项）
  P 场景与零误伤 公文/口播/文学场景自适应校准 + 多系真实文学笔锋样本零误伤（8 项）
  Q 语感声韵遥测 的字密度、四字格三连打、句尾撞韵、近距重词、呼吸分布、热区、塑料人名、loop集成（10 项）
  R v3架构与兼容 13×8正交矩阵、--list、三模式、146维语气虚词、旧画像兼容、KATE短查询修复（10 项）

用法：python tests/run_tests.py [-v]
退出码：0 全过，1 有失败。
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))

import scan  # noqa: E402
import loop  # noqa: E402
import style_profile as sp  # noqa: E402
import kickoff  # noqa: E402

VERBOSE = "-v" in sys.argv
PASS, FAIL = [], []


def ids(text, wl=None, prof=None, scene=None):
    return {i["id"] for i in scan.scan(text, whitelist=wl, profile=prof, scene=scene)["issues"]}


def ok(group, name, cond, detail=""):
    (PASS if cond else FAIL).append((group, name, detail))
    if VERBOSE or not cond:
        print(("  ok   " if cond else "  FAIL ") + "[%s] %s%s"
              % (group, name, ("  ← " + detail) if detail and not cond else ""))


def _make_docx(path, paragraphs):
    body = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % p for p in paragraphs)
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body>%s</w:body></w:document>' % body)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", xml.encode("utf-8"))


# ---------------------------------------------------------------- A 全量规则召回 (33)
RECALL = [
    ("flip", "这不是效率问题，而是制度问题。"),
    ("escalate", "这不仅体现在效率上，更深刻地作用于医患沟通。"),
    ("opener", "在当今社会，一切都在变化。"),
    ("closer", "综上所述，我们应当继续努力。"),
    ("triple", "首先，甲方案成本低。其次，乙方案周期短。最后，丙方案风险小。"),
    ("about_doc", "本文将讨论三个层面的问题。"),
    ("disclaimer", "这一点我无法确定。"),
    ("idiom_misuse", "旧方案早已成为昨日黄花，面对头部对手我们只能望其项背。"),
    ("colon_hint", "核心问题是：制度跟不上技术。关键还在于：执行层面缺人。"),
    ("colon_list", "项目进展情况具体如下：\n- 第一项工作已经完成\n- 第二项仍在推进"),
    ("em_dash", "正文开始。\n\n" + "这里——有个破折号。那里——也有一个。还有——一个。" * 3),
    ("authority", "研究表明这条路可行。数据显示转化率更高。"),
    ("essence", "这件事的本质在于协同，背后的本质是利益机制。"),
    ("only", "这是唯一的选择，也是唯一的出路。"),
    ("either", "我们要么推倒重来要么继续修补。我们要么全盘接受要么彻底决裂。"),
    ("advice", "记住：永远不要轻言放弃。我的建议是各位直接去现场调研。"),
    ("evenif", "就算付出再大代价我们也要做，就算面对再多阻力也绝不退缩。"),
    ("whybecause", "之所以推进缓慢是因为前期调研不够，之所以出现返工是因为标准不统一。"),
    ("frankly", "说实话，这项工作难度极大。说白了，就是资源不足。"),
    ("inflated_sig", "这一突破标志着新时代的开启，深刻见证了历史的巨变。"),
    ("abstract_pass", "持续进行全方位立体化深度协同赋能的核心机制是关键。在经历长达三年全方位深入调研后形成的方法体系在于落地。"),
    ("whenthen", "当系统在夜间完成全量数据更新时，工程师会收到通知。在系统进行高并发压力测试的过程中，必须有人值班。"),
    ("nominal", "我们要提升系统的可靠性、可用性、稳定性与规范化。"),
    ("dedede", "系统的底层的核心的机制的演进逻辑。"),
    ("connector", "此外，方案需要细化。与此同时，资源必须跟上。不仅如此，测试也要同步。从而确保交付。进而降低风险。换言之，不能掉以轻心。"),
    ("softadv", "她微微一笑，淡淡地看着远方，缓缓起身，轻轻关上了门。"),
    ("onesent", "他走了。\n\n她也走了。\n\n灯灭了。\n\n门关上了。\n\n然后呢。\n\n没有人回答。"),
    ("abstract_close", "从这一刻开始，所有人的命运彻底改写。从这一刻开始，历史翻开了新的一页。"),
    ("heading_echo", "### 系统架构设计\n系统架构设计是整个工程的核心基础。"),
    ("officialese", "我们要聚焦主责主业，持续发力，形成合力，狠抓落实。"),
    ("dead_meta", "技术是一把双刃剑，目前暴露的隐患只是冰山一角。"),
    ("somatic_cliche", "他瞳孔骤缩，喉头发紧，嘴里泛起一丝铁锈味。"),
    ("hollow_verb", "新方案实现了对传统瓶颈的突破，业务呈现出稳步增长的态势。"),
    ("pseudo_lit", "那一刻空气仿佛凝固了，她嘴角勾起一抹苦笑，心中涌起一阵酸楚。"),
    ("meta_frame", "如果把时间线拉长来看，这背后折射出的底层逻辑就是时代红利见顶。"),
    ("md_bold_list", "- **维度一**：系统吞吐量受限于锁竞争。\n- **维度二**：缓存命中率不足。\n- **维度三**：队列积压严重。\n- **维度四**：重试风暴放大延迟。"),
    ("hedge_stack", "从某种意义上说这有道理，在某种程度上也能接受，平心而论风险可控，客观来看不算太差。"),
    ("paren_aside", "这个方案看似省钱（或者说表面账面好看），实际落地周期很长（至少半年内见不到回头钱）。"),
]

for rid, text in RECALL:
    ok("A", "召回规则 " + rid, rid in ids(text))

# ---------------------------------------------------------------- B 豁免与对抗边界 (15)
q = "他说：「这不是钱的问题，而是原则问题。」"
ok("B", "引号内翻案腔不计数", "flip" not in ids(q))
ok("B", "引号内容被遮罩", scan.scan(q)["metrics"]["masked_quotes"] >= 1)

long_quote = "引用文献：「" + "这是很长的长篇引文没有任何AI特征但是很长。" * 30 + "这不是A而是B。」"
ok("B", "同段长篇引用(>400字)遮罩豁免", "flip" not in ids(long_quote))

unclosed_ascii_q = '他买了一台 24" 显示器放在工位上。\n\n这不是效率问题，而是制度问题。\n\n老王说 "明天再看" 便关了灯。'
ok("B", "对抗防穿透：单处ASCII直引号不跨行吞噬中段病灶", "flip" in ids(unclosed_ascii_q))

unclosed_cn_q = "第一段漏了后引号：“今天先说到这。\n\n这不是技术问题，而是权力边界问题。\n\n第三段补了另一句对话：“好的。”"
ok("B", "对抗防穿透：未闭合中文引号不跨空行吞噬中段病灶", "flip" in ids(unclosed_cn_q))

ok("B", "正常人类递进否定(不是…更是…)不误判翻案腔",
   "flip" not in ids("这事不是老王经手的，老张更是连听都没听说过。"))
ok("B", "跨逗号长分句翻案腔(不在于…也不在于…而在于…)精准召回",
   "flip" in ids("真正卡住进度的不在于基层人员不肯干活，也不在于设备老化，而在于三套审批表互相打架。"))
ok("B", "隐身翻案腔变体(表面上看…实则… / 看似…实则…)精准召回",
   "flip" in ids("这件事表面上看是预算吃紧，实则是三个部门互相推账。")
   and "flip" in ids("这套流程看似严密，实则漏洞百出。"))
ok("B", "正常描述句(表面上有划痕实际还能用)不误判翻案腔",
   "flip" not in ids("旧机床表面上有几道划痕，实际还能继续加工零件。"))
ok("B", "金句断语冒号(真相很残酷：/答案只有一个：)精准召回",
   "colon_hint" in ids("真相很残酷：老办法撑不过冬天。道理很简单：预算已经见底。"))
ok("B", "七月流火误指酷暑精准召回",
   "idiom_misuse" in ids("工人们顶着七月流火的酷暑坚守在露天矿场。"))

wl_text = "我们要赋能基层。持续赋能。全面赋能。深度赋能。系统赋能。"
ok("B", "白名单内不计", "officialese" not in ids(wl_text, ["赋能"]))
ok("B", "白名单忽略#注释行", "officialese" not in ids(wl_text, ["# 专有词表", "赋能"]))
ok("B", "无白名单时计", "officialese" in ids(wl_text, None))

cross = "巴西的LGPD、印度的DPDPA、日本的APPI，三部法都讲了同一件事，只是路径不同，结论一致。"
ok("B", "跨顿号并列不误判层叠的的", "dedede" not in ids(cross))

lexical_de = "我们的的确确达到了预期目的的标准，合同标的的金额也核对无误。"
ok("B", "词内的确/目的/标的不误判层叠的的", "dedede" not in ids(lexical_de))

cross_line = "第一段只说不仅人手不够\n第二段另起一行写更是预算见底的原因在于排期太紧"
ok("B", "跨换行不误拼递增对比", "escalate" not in ids(cross_line))

cross_either = "甲说要么今天把账结清？\n乙说明天要么再议。丙说要么下周？\n丁说要么算了。"
ok("B", "跨句跨行不误拼要么要么", "either" not in ids(cross_either))

# ---------------------------------------------------------------- C 段落构式与零主语精度 (9)
many_heads = "\n\n".join(["## 小节 %d\n这是第 %d 段的内容，用来测试小标题密度。" % (i, i) for i in range(1, 9)])
ok("C", "小标题密集不报错（已撤销）", not ({"headings"} & ids(many_heads)))

with_ref = "\n\n".join(["这是一段正常的段落。"] * 12)
ok("C", "零主语全有回指时不报", "zero_subj" not in ids(with_ref))

normal_svo = "\n\n".join([
    "第一段交代事情的起因。",
    "张三是组里资历最老的工程师，干了整整十二年。",
    "预算是今年最大的瓶颈，财务部只批了一半额度。",
    "老王需要三天时间把旧冷库的铁锁全部换掉。",
    "服务器在凌晨三点是需要重启维护的，不能硬扛。",
    "这套办法应该能撑过年底的结算高峰期。",
    "车间主任是一位不爱多说话的老钳工。",
])
ok("C", "正常具体名词主语句绝不误报零主语", "zero_subj" not in ids(normal_svo))

adverb = "\n\n".join([
    "开头一段，交代背景和前提。",
    "值得注意的是这个方案有代价，但代价可控。",
    "进一步分析可以发现成本主要在后期，前期反而便宜。",
    "同时还要考虑人员培训的时间，这部分常被低估。",
    "此外预算需要留出余量，否则中途会卡住。",
    "从长期看这笔投入是划算的，短期则要咬牙。",
    "总之这件事值得做，但不要低估难度和周期。",
])
ok("C", "状语开头不算零主语", "zero_subj" not in ids(adverb))

bare_more = ["开始一段，讲背景。"] + ["更重要的是在执行层面落实，这一点常被忽略。"] * 8
ok("C", "更重要的是段首零主语精准召回", "zero_subj" in ids("\n\n".join(bare_more)))

bare_key = ["开始一段，讲背景。"] + ["关键在于制度供给和资源调配。"] * 8
ok("C", "关键在于段首零主语精准召回", "zero_subj" in ids("\n\n".join(bare_key)))

bare_deny = ["开始一段，讲背景。"] + ["不可否认的是，这套机制短期确实省了钱。"] * 8
ok("C", "不可否认的是段首零主语精准召回", "zero_subj" in ids("\n\n".join(bare_deny)))

iso3_paras = "\n\n".join(["甲乙丙丁戊己庚。辛壬癸子丑寅卯。辰巳午未申酉戌。"] * 10)
ok("C", "十段连续三句同构精准召回", "iso3" in ids(iso3_paras))

short_paras = "\n\n".join(["甲乙丙丁戊己庚。辛壬癸子丑寅卯。辰巳午未申酉戌。"] * 4)
ok("C", "不足十段时不虚报段落同构", "iso3" not in ids(short_paras))

# ---------------------------------------------------------------- D 双门与单峰放行 (4)
short_one = "这是一句话——只有一次破折号。"
ok("D", "短文单次破折号不报", "em_dash" not in ids(short_one))
ok("D", "长文多次破折号要报",
   "em_dash" in ids("正文开始。\n\n" + "这里——有个破折号。那里——也有一个。还有——一个。" * 3))
ok("D", "单处塑料死喻放行不误伤",
   "dead_meta" not in ids("目前看到的只是冰山一角。" + "老周把账本翻到最后一页核对电费单。" * 12))
ok("D", "单处生理情绪高峰放行不误伤",
   "somatic_cliche" not in ids("他额头渗出冷汗。" + "随后他把茶碗盖磕了三次才合拢，没吭声。" * 12))

# ---------------------------------------------------------------- E 零宽隐形作弊拦截与 BOM 兼容 (6)
ok("E", "正中零宽字符判违规", "zero_width" in ids("正常文字\u200b混入零宽。"))
ok("E", "双向覆盖符与隐形算子符精准拦截",
   "zero_width" in ids("正常文字\u202e混入方向符") and "zero_width" in ids("正常文字\u2061混入隐形算子"))
zw_six = scan.scan("甲\u200b乙\u200b丙\u200b丁\u200b戊\u200b己\u200b庚", samples=2)
zw_item = next((i for i in zw_six["issues"] if i["id"] == "zero_width"), {})
ok("E", "零宽字符统计真实总命中数而非截断于samples上限",
   zw_item.get("hits") == 6 and len(zw_item.get("locations", [])) == 2)
ok("E", "正常文本不判违规", "zero_width" not in ids("正常文字，没有任何隐藏字符。"))

with tempfile.TemporaryDirectory() as td_bom:
    bom_clean = os.path.join(td_bom, "bom_clean.txt")
    with open(bom_clean, "wb") as f:
        f.write(b"\xef\xbb\xbf" + "老周把搪瓷缸放在柜台角，核对了三遍铜板。".encode("utf-8"))
    t_bom = scan.read_text(bom_clean)
    ok("E", "文件头UTF-8 BOM自动剥离不冤判作弊", "zero_width" not in ids(t_bom))

    bom_cheat = os.path.join(td_bom, "bom_cheat.txt")
    with open(bom_cheat, "wb") as f:
        f.write(b"\xef\xbb\xbf" + "老周把\ufeff搪瓷缸放在柜台角。".encode("utf-8"))
    t_cheat = scan.read_text(bom_cheat)
    ok("E", "UTF-8 BOM文件正中夹零宽仍精准拦截", "zero_width" in ids(t_cheat))

# ---------------------------------------------------------------- F 撤销 (3)
uniform = "。".join(["这是一个长度完全相同的句子共十六个字"] * 10) + "。"
ok("F", "句长均匀不再报（配对实测无差异）", "sentence_cv" not in ids(uniform))
ok("F", "被字句不再报", "beisentence" not in ids("方案被否决了。计划被推迟了。预算被压缩了。"))
ok("F", "进行加动词不再报", "progress" not in ids("我们进行了分析工作，也进行了讨论工作。"))

# ---------------------------------------------------------------- G 规则元数据与编译完整性 (5)
need = {"id", "tier", "basis", "name", "pat", "per_kilo", "min_hits", "advice", "src"}
bad = [r.get("id") for r in scan.RULES if not need.issubset(r)]
ok("G", "规则字段完整", not bad, str(bad))
try:
    for r in scan.RULES:
        re.compile(r["pat"])
    ok("G", "全部正则可编译", True)
except re.error as e:
    ok("G", "全部正则可编译", False, str(e))
tiers = {r["tier"] for r in scan.RULES}
ok("G", "分级合法", tiers.issubset({"X", "S", "A", "B"}), str(tiers))
bases = {r["basis"] for r in scan.RULES}
ok("G", "依据分级合法", bases.issubset({"paired", "corpus", "release", "editorial"}), str(bases))
dup = [r["id"] for r in scan.RULES]
ok("G", "规则 id 唯一", len(dup) == len(set(dup)))

# ---------------------------------------------------------------- H 个人画像基线与引文脱敏 (8)
dash_draft = "甲——乙。" * 12 + "丙" * 120
prof_dash = {"tolerance": 1.5, "s_tolerance": 2.5,
             "rules": {"em_dash": {"mean": 60.0}}, "whitelist": []}
ok("H", "无画像时报破折号", "em_dash" in ids(dash_draft))
ok("H", "有画像时不报（作者本就是该密度）", "em_dash" not in ids(dash_draft, prof=prof_dash))

flip_draft = "这不是效率问题，而是制度问题。" + "正文内容。" * 60
prof_flip = {"tolerance": 1.5, "s_tolerance": 2.5,
             "rules": {"flip": {"mean": 3.0}}, "whitelist": []}
ok("H", "无画像时 S 级翻案腔必报", "flip" in ids(flip_draft))
ok("H", "有画像时 S 级按个人基线放宽", "flip" not in ids(flip_draft, prof=prof_flip))

ok("H", "画像白名单合并生效",
   "officialese" not in ids("赋能。赋能。赋能。赋能。赋能。" + "正文。" * 80,
                            prof={"whitelist": ["赋能"], "rules": {}}))

prof_low = {"tolerance": 1.5, "s_tolerance": 2.5,
            "rules": {"em_dash": {"mean": 0.2}}, "whitelist": []}
ok("H", "个人基线更低时不反向收紧通用阈值", "em_dash" in ids(dash_draft, prof=prof_low))

with tempfile.TemporaryDirectory() as td_q:
    qf1 = os.path.join(td_q, "q1.txt")
    qf2 = os.path.join(td_q, "q2.txt")
    # 第三人称叙事旧稿，仅在角色对白引号内出现「我」与反讽官话
    q_body = ("老周合上账本，指着墙上的横幅没吭声。受访者说：「我觉得这不是态度问题，而是咱们赋能抓手没有形成合力。」"
              "老周转身去冷库锁好了铁门，把钥匙揣进兜里。") * 3
    for qp_ in (qf1, qf2):
        with open(qp_, "w", encoding="utf-8", newline="\n") as f:
            f.write(q_body)
    q_prof_p = os.path.join(td_q, "qprof.json")
    sp.build([qf1, qf2], store=q_prof_p, min_chars=50)
    q_prof = sp.load(q_prof_p)
    ok("H", "build构建个人基线时忽略引号内他人官话与翻案腔",
       q_prof["rules"]["flip"]["mean"] == 0.0 and q_prof["rules"]["officialese"]["mean"] == 0.0)
    ok("H", "叙述者第一人称统计自动剔除角色对白引号内的『我/咱们』",
       q_prof["baseline"]["first_person"] == 0.0 and scan.scan(q_body)["metrics"]["first_person"] == 0)

# ---------------------------------------------------------------- I 改写守卫与停止红线 (7)
long_base = "这是一篇完整的长文，包含详细的背景介绍、问题分析、具体方案以及后续推进计划。我们需要认真评估每一个细节。" * 5
extreme_rev = "首先是技术选型，其次是人员协同。"
g_extreme = loop.evaluate_revision(extreme_rev, long_base)
ok("I", "极端删改实词保留率地板拦截", g_extreme.get("retention", 1.0) < 0.20)
ok("I", "字数剧变超20%触发停止红线警告", "±20%" in g_extreme.get("warn", ""))

normal_doc = "人工智能正在深刻改变现代社会的各个行业和生产组织形式。许多企业已经开始探索自动化技术在日常业务中的实际应用场景，以期降低运营成本并提升协同效率。"
normal_rev = normal_doc.replace("各个行业", "诸多行业").replace("实际应用场景", "具体落地场景")
g_normal = loop.evaluate_revision(normal_rev, normal_doc)
ok("I", "正常微创修改保留率达标且无误警", g_normal.get("retention", 0.0) >= 0.85 and not g_normal.get("warn"))

chopped_rev = "人工智能在变。行业也在变。企业开始探索。他们用自动化。为了降低成本。为了提升效率。大家都这么干。效果还算不错。"
g_chopped = loop.evaluate_revision(chopped_rev, normal_doc)
ok("I", "长句稿被剁成短于15字碎句时触发红线", "15 字" in g_chopped.get("warn", ""))

short_script_base = ("先看这组账单。电费涨了三成。冷库不敢停机。老张连夜查表。发现阀门漏气。换件只要八十。"
                     "财务核对底单。月底结清尾款。车间恢复排班。全组准点下班。")
short_script_rev = short_script_base.replace("换件只要八十", "换件花了八十")
g_script = loop.evaluate_revision(short_script_rev, short_script_base)
ok("I", "原稿即属口播/短剧短句体裁(<15字)时不误报碎句红线",
   "15 字" not in g_script.get("warn", "") and not g_script.get("warn"))

noisy_doc = "同一段八字噪声词在文里反复出现，同一段八字噪声词让人没法正常读，同一段八字噪声词纯粹是为了刷分。"
ok("I", "正文8字片段重复三次检出语义噪声", loop.content_guard(noisy_doc)["noise_runs"] >= 1)

md_tables = "\n\n".join(["| 指标名称 | 当前数值 |\n|---|---|\n| 响应耗时 | 12ms |" for _ in range(4)]) + "\n\n老周核对了四组机房监控记录。"
ok("I", "Markdown重复表头不误报8字语义噪声", loop.content_guard(md_tables)["noise_runs"] == 0)

# ---------------------------------------------------------------- J 文风画像算法、整句窗口与跨格式 docx (10)
ok("J", "FEATS特征名严格唯一（无重复p:—）", len(sp.FEATS) == len(set(sp.FEATS)))
ok("J", "FEATS包含中文弯双引号特征", "p:“" in sp.FEATS and "p:”" in sp.FEATS)

excerpt_raw = "# 第一章 标题行应跳过\n\n老张把搪瓷缸放在柜台角，缸底掉了一块白瓷。他低头数了三遍铜板，始终差两文钱。" + "后来铺子里进来了两个挑夫，把濡湿的麻袋往地上一撂，震得算盘珠子乱跳。" * 4
ex_clean = sp._clean_excerpt(excerpt_raw, max_chars=140)
ok("J", "锚点切片跳过标题且在句末标点完整收口",
   not ex_clean.startswith("#") and ex_clean.endswith("。"))

win_src = "第一句正好二十个字用来测试整句切窗边界。第二句也是完整的二十个字绝不该被拦腰切断。第三句同样保持完整句末句号收尾不断裂。" * 3
wins = sp._sentence_windows(win_src, win=90)
ok("J", "滚动Delta窗口按完整句界聚合不拦腰截断句子",
   len(wins) >= 2 and all(seg.rstrip().endswith("。") for _, seg in wins))

author_doc1 = "因为这个问题的根源在底层架构，所以需要认真评估。虽然前期投入大，但是长远看值得。" * 3
author_doc2 = "我们在实际操作中发现，统一接口至关重要。通过建立清晰规范，团队可以减少沟通损耗。" * 3
author_t = "因为团队在扩张，所以模式必须调整。虽然短期阵痛，但是规范建立后效率就会释放。" * 2
luxun_t = "我翻开历史一查，满本都写着两个字是吃人！黑漆漆的，不知是日是夜。赵家的狗又叫起来了。" * 2

with tempfile.TemporaryDirectory() as td:
    f1 = os.path.join(td, "doc1.txt")
    f2 = os.path.join(td, "doc2.txt")
    f3 = os.path.join(td, "doc3.txt")
    for fp_, content_ in [(f1, author_doc1), (f2, author_doc2)]:
        with open(fp_, "w", encoding="utf-8", newline="\n") as f:
            f.write(content_)
    prof_p = os.path.join(td, "prof.json")
    sp.build([f1, f2], store=prof_p, min_chars=50)
    prof = sp.load(prof_p)
    d_auth, _, _ = sp.delta_of(author_t, prof)
    d_other, _, _ = sp.delta_of(luxun_t, prof)
    ok("J", "Burrows Delta 排序正确（同作者 < 异作者）", d_auth < d_other)
    ok("J", "留一法正对照结构完整", "entry_rate" in prof.get("control", {}))

    old_sm = prof["baseline"]["sent_mean"]
    with open(f3, "w", encoding="utf-8", newline="\n") as f:
        f.write(("我今天只写极短句。每句都只有七八字。绝不写长定语。" * 8))
    sp.build([f3], append=True, store=prof_p, min_chars=50)
    prof2 = sp.load(prof_p)
    new_only_sm = 8.0
    ok("J", "增量append按衰减合并句长基线而非直接覆盖",
       new_only_sm < prof2["baseline"]["sent_mean"] < old_sm)

    docx_p = os.path.join(td, "draft.docx")
    _make_docx(docx_p, [
        "研发与财务（R&amp;D &lt;一期&gt;）今天完成了对账。",
        "老周把三份合同锁进了铁皮柜，确认金额分毫不差。" * 5,
    ])
    docx_txt = scan.read_text(docx_p)
    ok("J", "read_text直读docx并正确反转义XML实体",
       "R&D <一期>" in docx_txt and "&amp;" not in docx_txt)
    rc_chk = sp.check(docx_p, store=prof_p)
    ok("J", "style_profile check直读docx不抛编码崩溃", rc_chk == 0)

    env_j = dict(os.environ, WRITING_LOOP_HOME=td)
    sp.save(prof2, os.path.join(td, "jtest.json"))
    p_chk_json = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "scripts", "style_profile.py"),
         "check", docx_p, "--name", "jtest", "--json"],
        env=env_j, capture_output=True, text=True, encoding="utf-8", timeout=15
    )
    p_dft_json = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "scripts", "style_profile.py"),
         "drift", docx_p, "--name", "jtest", "--win", "80", "--json"],
        env=env_j, capture_output=True, text=True, encoding="utf-8", timeout=15
    )
    chk_obj = json.loads(p_chk_json.stdout) if p_chk_json.returncode == 0 else {}
    dft_obj = json.loads(p_dft_json.stdout) if p_dft_json.returncode == 0 else {}
    ok("J", "style_profile check与drift均支持结构化--json输出",
       chk_obj.get("ok") is True and "top_deviations" in chk_obj
       and dft_obj.get("ok") is True and len(dft_obj.get("windows", [])) >= 1)

# ---------------------------------------------------------------- K 管道编码与缺依赖优雅降级 (3)
tricky_payload = json.dumps(
    {"texts": ["发展改革委发布最新通知，说明这项方案已经在基层落地。"], "bits": 4, "agg": "eq"},
    ensure_ascii=False,
)
proc = subprocess.run(
    [sys.executable, os.path.join(ROOT_DIR, "scripts", "score_batch.py")],
    input=tricky_payload, capture_output=True, text=True, encoding="utf-8", timeout=30
)
try:
    batch_json = json.loads(proc.stdout)
    valid_json = isinstance(batch_json, dict) and ("ok" in batch_json)
except Exception:
    batch_json, valid_json = {}, False
ok("K", "score_batch管道输入含0x8f敏感汉字(发)不抛编码崩溃且返回合法JSON", valid_json, repr(proc.stdout[:120]))
ok("K", "score_batch在已装或未装torch环境下均给出结构化状态而非空输出",
   batch_json.get("ok") is True or bool(batch_json.get("error")))

bad_pipe = subprocess.run(
    [sys.executable, os.path.join(ROOT_DIR, "scripts", "score_batch.py")],
    input="{bad_json", capture_output=True, text=True, encoding="utf-8", timeout=15
)
ok("K", "score_batch非法载荷返回退出码2与错误JSON",
   bad_pipe.returncode == 2 and "载荷解析失败" in bad_pipe.stdout)

# ---------------------------------------------------------------- L 开局章法与语域组装 (8)
ok("L", "kickoff覆盖全部10大核心场景", len(kickoff.SCENES) >= 10)

p_essay = kickoff.build_kickoff_prompt("技术官僚与基层损耗", scene="杂文随笔", stance="刺破套话")
ok("L", "杂文随笔Prompt包含正反合与流水句章法",
   "正题" in p_essay and "反题" in p_essay and "流水句" in p_essay)
ok("L", "kickoff注入语域旋钮与动笔前三行微骨架",
   "语域旋钮" in p_essay and "[起笔切口]" in p_essay and "[中段变奏]" in p_essay)
ok("L", "kickoff彻底剔除端架子套话与病句",
   "拥有深厚思想锋芒" not in p_essay and "断然断言" not in p_essay and "顶级主笔" not in p_essay)

p_alias = kickoff.build_kickoff_prompt("破界之战", scene="修仙网文")
ok("L", "kickoff兼容修仙网文与常见文体别名", "四阶推进" in p_alias)

p_baimiao = kickoff.build_kickoff_prompt("除夕夜小站", scene="白描叙事")
ok("L", "白描叙事Prompt含器物磨损与禁点破寓意准则",
   "磨损" in p_baimiao and "点破寓意" in p_baimiao)

with tempfile.TemporaryDirectory() as td_k:
    ex_f = os.path.join(td_k, "ex.docx")
    _make_docx(ex_f, ["他把那张盖着红章的买断协议折成四折，塞进秋裤贴肉的口袋。人跟厂子两清，原来只需要三分钟。"])
    rc_k = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "scripts", "kickoff.py"),
         "国企改制记忆", "--scene", "白描叙事", "--exemplar", ex_f],
        capture_output=True, text=True, encoding="utf-8", timeout=15
    )
    ok("L", "kickoff命令行支持--exemplar直读docx真人样例",
       rc_k.returncode == 0 and "买断协议折成四折" in rc_k.stdout)

    env_k = dict(os.environ, WRITING_LOOP_HOME=td_k)
    pf1, pf2 = os.path.join(td_k, "p1.txt"), os.path.join(td_k, "p2.txt")
    for pfp_, ptxt_ in [(pf1, author_doc1), (pf2, author_doc2)]:
        with open(pfp_, "w", encoding="utf-8", newline="\n") as f:
            f.write(ptxt_)
    subprocess.run([sys.executable, os.path.join(ROOT_DIR, "scripts", "style_profile.py"),
                    "build", pf1, pf2, "--name", "utest", "--min-chars", "50"],
                   env=env_k, capture_output=True, text=True, encoding="utf-8", timeout=15)
    rc_kp = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "scripts", "kickoff.py"),
         "研发流程改造", "--scene", "管理汇报", "--profile", "utest"],
        env=env_k, capture_output=True, text=True, encoding="utf-8", timeout=15
    )
    ok("L", "kickoff接入--profile同步注入表达DNA与KATE样例",
       rc_kp.returncode == 0 and "表达指纹：" in rc_kp.stdout and "样例 1" in rc_kp.stdout)

# ---------------------------------------------------------------- M 零返工行号定位与首句大纲 (5)
loc_doc = "第一行正常交代时间地点。\n\n第三行依然正常推进。\n第四行写这不是技术问题，而是制度问题。"
loc_res = scan.scan(loc_doc)
flip_issue = next((i for i in loc_res["issues"] if i["id"] == "flip"), {})
ok("M", "正则命中输出精确1-based行号与上下文切片",
   bool(flip_issue.get("locations")) and flip_issue["locations"][0]["line"] == 4
   and "[行4]" in flip_issue.get("sample", [""])[0])

iso3_res = scan.scan(iso3_paras)
iso3_issue = next((i for i in iso3_res["issues"] if i["id"] == "iso3"), {})
ok("M", "段落同构iso3输出精确行号定位而非无头报警",
   bool(iso3_issue.get("locations")) and iso3_issue["locations"][0]["line"] == 1)

zs_res = scan.scan("\n\n".join(bare_more))
zs_issue = next((i for i in zs_res["issues"] if i["id"] == "zero_subj"), {})
ok("M", "段首零主语输出精确行号定位",
   bool(zs_issue.get("locations")) and zs_issue["locations"][0]["line"] == 3)

ol_doc = "\n\n".join(["第%d段首句交代具体进展。随后补充第二句细节。" % i for i in range(1, 7)])
ol = scan.extract_outline(ol_doc)
ok("M", "extract_outline准确抽取正文首句与中段区间",
   ol["total_paras"] == 6 and ol["mid_range"] == [3, 4] and ol["items"][2]["in_mid_third"] is True)

l_s, l_e = scan.offset_span_to_lines("甲\n乙\n丙\n丁\n", 2, 4)
ok("M", "offset_span_to_lines准确映射分段行号闭区间", (l_s, l_e) == (2, 3))

# ---------------------------------------------------------------- N Markdown 结构免疫 (5)
_FENCE = "\x60" * 3
md_mixed = "\n".join([
    "---",
    "title: 测试文稿",
    "---",
    "",
    "# 主标题",
    "",
    "| 列一 | 列二 |",
    "|---|---|",
    "| 甲甲 | 乙乙 |",
    "| 丙丙 | 丁丁 |",
    "| 戊戊 | 己己 |",
    "",
    _FENCE + "python",
    "# 代码里的引号与句式不应计入正文",
    'msg = "这不是效率问题，而是制度问题。"',
    _FENCE,
    "",
    "老周早上八点打开冷库铁锁，核对了三遍电表读数。",
    "",
    "十点半县里检查组到了院门口，先问台账装订好了没有。",
])
md_res = scan.scan(md_mixed)
ok("N", "YAML头代码块与表格行不污染正文段数与引号计数",
   md_res["metrics"]["paragraphs"] == 2 and md_res["metrics"]["masked_quotes"] == 0)
ok("N", "代码块内伪翻案腔不误报", "flip" not in {i["id"] for i in md_res["issues"]})
ok("N", "小标题首句重复(heading_echo)在Markdown遮罩下仍正常检出",
   "heading_echo" in ids("### 核心调度策略\n核心调度策略决定了吞吐上限。"))
ok("N", "带序号小标题首句重复(### 一、…)同样精准检出",
   "heading_echo" in ids("### 一、核心调度策略   \n\n核心调度策略决定了吞吐上限。"))

md_link_doc = "详见[审计报告](https://example.com/2026/very/long/path/that/would/inflate/sentence/length/by/eighty/chars)第十四页。"
md_link_m = scan.scan(md_link_doc)["metrics"]
ok("N", "Markdown超长链接URL自动遮罩不虚增句长与字数分母",
   md_link_m["chars"] < 25 and (md_link_m["sent_mean"] or 99) < 25)

# ---------------------------------------------------------------- O 双端技能规范、干货纯净度与协议锁定 (15)
def _parse_strict_yaml_map(raw_block):
    """零依赖严格解析两级 YAML（校验无制表符、键名无引号、嵌套字符串显式双引号）。"""
    top = {}
    cur_map = None
    for raw_ln in raw_block.splitlines():
        if not raw_ln.strip() or raw_ln.lstrip().startswith("#"):
            continue
        if "\t" in raw_ln:
            raise ValueError("tab character in YAML: " + repr(raw_ln))
        indent = len(raw_ln) - len(raw_ln.lstrip(" "))
        k, sep, v = raw_ln.strip().partition(":")
        if not sep or not re.match(r"^[a-zA-Z0-9_-]+$", k):
            raise ValueError("invalid YAML key: " + repr(raw_ln))
        v = v.strip()
        if indent == 0:
            if not v:
                cur_map = {}
                top[k] = cur_map
            else:
                cur_map = None
                top[k] = v
        elif indent == 2 and isinstance(cur_map, dict):
            cur_map[k] = v
        else:
            raise ValueError("unexpected YAML indent: " + repr(raw_ln))
    return top


def _unquote(v):
    if isinstance(v, str) and len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    return v


skill_path = os.path.join(ROOT_DIR, "SKILL.md")
skill_raw = open(skill_path, "rb").read()
skill_txt = skill_raw.decode("utf-8")
ok("O", "SKILL.md无UTF-8 BOM且以标准---换行开头（防OpenAI/Codex解析器拒绝）",
   not skill_raw.startswith(b"\xef\xbb\xbf") and skill_raw.startswith(b"---\n"))

fm_match = re.match(r"^---\n(.*?)\n---\n", skill_txt, re.DOTALL)
fm_block = fm_match.group(1) if fm_match else ""
fm_bytes = len(fm_block.encode("utf-8"))
try:
    fm_map = _parse_strict_yaml_map(fm_block) if fm_block else {}
except Exception as _ye:
    fm_map = {"__err__": str(_ye)}

ALLOWED_SKILL_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
ok("O", "SKILL.md顶层字段100%在Anthropic/OpenAI官方白名单内",
   bool(fm_map) and set(fm_map.keys()).issubset(ALLOWED_SKILL_KEYS), str(list(fm_map.keys())))

sk_name = _unquote(fm_map.get("name", ""))
ok("O", "SKILL.md的name符合a-z0-9连字符规范且不含保留词",
   sk_name == "writing-loop" and 1 <= len(sk_name) <= 64
   and bool(re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", sk_name))
   and "anthropic" not in sk_name and "claude" not in sk_name)

raw_desc = fm_map.get("description", "")
sk_desc = _unquote(raw_desc)
ok("O", "SKILL.md的description双引号包裹、≤1024字符、零XML尖括号且含代码排他边界",
   isinstance(raw_desc, str) and raw_desc.startswith('"') and raw_desc.endswith('"')
   and 1 <= len(sk_desc) <= 1024 and "<" not in sk_desc and ">" not in sk_desc
   and "写脚本" not in sk_desc and "程序脚本" in sk_desc and "代码重构" in sk_desc)

raw_compat = fm_map.get("compatibility", "")
sk_compat = _unquote(raw_compat)
sk_meta = fm_map.get("metadata", {})
ok("O", "SKILL.md的compatibility≤500字符且metadata值全为双引号字符串",
   isinstance(raw_compat, str) and 1 <= len(sk_compat) <= 500
   and "<" not in sk_compat and ">" not in sk_compat
   and isinstance(sk_meta, dict) and bool(sk_meta)
   and all(isinstance(mv, str) and mv.startswith('"') and mv.endswith('"') for mv in sk_meta.values()))

ok("O", "SKILL.md的YAML头小于600字节且全文≤140行（远低于官方500行上限）",
   fm_bytes < 600 and len(skill_txt.splitlines()) <= 140 and "第四节底线" not in skill_txt,
   "bytes=%d,lines=%d" % (fm_bytes, len(skill_txt.splitlines())))

md_rel_links = re.findall(r"\[[^\]]+\]\(([^)#]+)\)", skill_txt)
links_ok = bool(md_rel_links) and all(
    not lk.startswith(("http://", "https://", "/"))
    and lk.count("/") == 1
    and os.path.isfile(os.path.join(ROOT_DIR, lk))
    for lk in md_rel_links
)
nested_ref_hops = []
for ref_fn in os.listdir(os.path.join(ROOT_DIR, "references")):
    if ref_fn.endswith(".md"):
        rt = open(os.path.join(ROOT_DIR, "references", ref_fn), encoding="utf-8").read()
        if re.search(r"\[[^\]]+\]\([^)]+\.md\)", rt) or re.search(r"(?:详见|写在|见)\s*`[^`]+\.md`", rt):
            nested_ref_hops.append(ref_fn)
ok("O", "SKILL.md引用链接均为单层相对路径且references内部零嵌套追读链",
   links_ok and not nested_ref_hops, str({"links": md_rel_links, "nested": nested_ref_hops}))

openai_yaml_p = os.path.join(ROOT_DIR, "agents", "openai.yaml")
oy_raw = open(openai_yaml_p, "rb").read() if os.path.isfile(openai_yaml_p) else b""
try:
    oy_map = _parse_strict_yaml_map(oy_raw.decode("utf-8")) if oy_raw else {}
except Exception as _oe:
    oy_map = {"__err__": str(_oe)}
oy_if = oy_map.get("interface", {}) if isinstance(oy_map.get("interface"), dict) else {}
oy_pol = oy_map.get("policy", {}) if isinstance(oy_map.get("policy"), dict) else {}
oy_short = _unquote(oy_if.get("short_description", ""))
oy_prompt = _unquote(oy_if.get("default_prompt", ""))
oy_color = _unquote(oy_if.get("brand_color", ""))
ok("O", "agents/openai.yaml符合OpenAI界面规范（short_description 25-64字且含$writing-loop）",
   bool(oy_raw) and not oy_raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in oy_raw
   and 25 <= len(oy_short) <= 64
   and "$writing-loop" in oy_prompt
   and bool(re.match(r"^#[0-9A-Fa-f]{6}$", oy_color))
   and oy_pol.get("allow_implicit_invocation") == "true",
   "short_len=%d" % len(oy_short))

all_skill_mds = []
non_dry_clutter = []
for walk_root, dirs, files in os.walk(ROOT_DIR):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for fn in files:
        rel_f = os.path.relpath(os.path.join(walk_root, fn), ROOT_DIR).replace("\\", "/")
        if fn == "SKILL.md":
            all_skill_mds.append(rel_f)
        if (fn.startswith(("writing_loop_", "specs_", "bench"))
                or "测频" in fn
                or fn.endswith((".csv", ".tmp", ".log", ".bak"))):
            non_dry_clutter.append(rel_f)
ok("O", "全仓仅唯一根级SKILL.md（零嵌套技能索引冲突）", all_skill_mds == ["SKILL.md"], str(all_skill_mds))
ok("O", "仓库仅含技能干性内容（无测频表、调研文档与临时文件残留）",
   not non_dry_clutter, str(non_dry_clutter))

sys.path.insert(0, ROOT_DIR)
import install as inst_mod
with tempfile.TemporaryDirectory() as td_inst:
    dst_inst = os.path.join(td_inst, "writing-loop")
    inst_mod.copy_skill(ROOT_DIR, dst_inst)
    ok("O", "install.py部署目标仅保留纯净运行时（含agents/openai.yaml且剥离tests/install.py）",
       os.path.isfile(os.path.join(dst_inst, "SKILL.md"))
       and os.path.isfile(os.path.join(dst_inst, "agents", "openai.yaml"))
       and os.path.isfile(os.path.join(dst_inst, "scripts", "scan.py"))
       and not os.path.exists(os.path.join(dst_inst, "install.py"))
       and not os.path.exists(os.path.join(dst_inst, "README.md"))
       and not os.path.exists(os.path.join(dst_inst, "tests")))

lic_txt = open(os.path.join(ROOT_DIR, "LICENSE"), encoding="utf-8").read()
notice_txt = open(os.path.join(ROOT_DIR, "NOTICE.md"), encoding="utf-8").read()
ok("O", "根LICENSE采用完整GPL-3.0保守协议且与SKILL/NOTICE一致",
   "GNU GENERAL PUBLIC LICENSE" in lic_txt and "Version 3, 29 June 2007" in lic_txt
   and _unquote(fm_map.get("license", "")) == "GPL-3.0-only" and "GPL-3.0" in notice_txt)

sums_file = os.path.join(ROOT_DIR, "engine", "SHA256SUMS.txt")
engine_intact = os.path.isfile(sums_file)
bad_sums = []
if engine_intact:
    for line in open(sums_file, encoding="utf-8").read().splitlines():
        if not line.strip():
            continue
        exp_hash, rel_p = line.strip().split(None, 1)
        rel_p = rel_p.lstrip("*").strip()
        if rel_p.startswith("./"):
            rel_p = rel_p[2:]
        if rel_p == "SKILL.md":
            if not os.path.isfile(os.path.join(ROOT_DIR, "engine", "SKILL.md.template")):
                bad_sums.append("SKILL.md.template:missing")
            continue
        abs_p = os.path.join(ROOT_DIR, "engine", rel_p)
        if not os.path.isfile(abs_p):
            bad_sums.append(rel_p + ":missing")
            continue
        got_hash = hashlib.sha256(open(abs_p, "rb").read()).hexdigest()
        if got_hash != exp_hash:
            bad_sums.append(rel_p)
ok("O", "内嵌engine组件通过SHA256SUMS字节级完整性校验", engine_intact and not bad_sums, str(bad_sums))

readme_txt = open(os.path.join(ROOT_DIR, "README.md"), encoding="utf-8").read()
doc_self_issues = (scan.scan(skill_txt, profile=None)["issues"]
                   + scan.scan(readme_txt, profile=None)["issues"])
ok("O", "SKILL.md与README.md自身通过机械扫描零违例",
   len(doc_self_issues) == 0, str([i["id"] for i in doc_self_issues]))

crlf_or_bom_bad = []
for walk_root, dirs, files in os.walk(ROOT_DIR):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "engine")]
    for fn in files:
        if (fn.endswith((".py", ".md", ".yaml", ".yml", ".txt", ".csv", ".json"))
                or fn in ("LICENSE", ".gitignore", ".gitattributes")):
            full_p = os.path.join(walk_root, fn)
            raw_b = open(full_p, "rb").read()
            if b"\r\n" in raw_b or raw_b.startswith(b"\xef\xbb\xbf"):
                crlf_or_bom_bad.append(os.path.relpath(full_p, ROOT_DIR))
ok("O", "全仓自有代码、YAML与文档100%纯LF且无UTF-8 BOM", not crlf_or_bom_bad, str(crlf_or_bom_bad))

# ---------------------------------------------------------------- P 场景自适应校准与真实文学样本零误伤 (8)
official_doc = (
    "各有关处室现将第四季度核查事项通知如下：\n"
    "1. **台账核验**：各单位须于十月十五日前提交原始票据。\n"
    "2. **预算对账**：财务科按科室复核差额并书面签字。\n"
    "3. **设备盘点**：后勤处逐台核对冷机编号与维修记录。\n"
    "4. **时限要求**：逾期未报的科室由分管领导书面说明。\n"
)
ok("P", "机关公文场景豁免正常条款冒号列表与粗体条列",
   "colon_list" not in ids(official_doc, scene="机关公文")
   and "md_bold_list" not in ids(official_doc, scene="公文"))
ok("P", "机关公文场景仍严格拦截公文空转黑话(赋能/抓手)",
   "officialese" in ids("各单位要持续发力、深度融合、全面赋能，找准工作抓手，形成合力狠抓落实。", scene="机关公文"))

oral_script = "先看电费单。\n\n涨了三成。\n\n谁来掏钱？\n\n业主不干。\n\n物业装傻。\n\n账就这么悬着。"
ok("P", "口播脚本场景豁免短句单句成段", "onesent" not in ids(oral_script, scene="口播脚本"))

lit_bold = "秋雨连着下了三天。\n\n- **第一点**：屋檐滴水不断。\n- **第二点**：院里青苔打滑。\n"
ok("P", "文学散文场景收紧粗体标签清单(2条即拦截)", "md_bold_list" in ids(lit_bold, scene="文学散文"))

master_specimens = [
    ("冲淡烟火样本", "文学散文",
     "过了白露，菜场里头就见着茨菰了，带着湿泥，顶上抽着一点嫩白芽。卖茨菰的老头不吆喝，只拿一把小刷子慢吞吞刷泥，"
     "谁挑拣太久，他倒也不恼，抬头看你一眼，说：「这东西炖肉才见好，光看皮相看不出来。」\n\n"
     "我称了两斤，顺道去巷口切半斤五花肉。屠户正把剔骨刀在青石上蹭两下，问我今天怎么想起吃茨菰。"
     "我说秋风起了，灶上得炖点压胃口的东西。他笑笑，多搭了一截带脆骨的边角料，用荷叶一裹，麻绳十字一勒，提在手里沉甸甸的。"),
    ("浓墨奇喻样本", "白描叙事",
     "客散了，紫红绒布桌面上印着一圈圈冷茶渍，像谁生前留下的暗疮。她靠着凉丝丝的玻璃门站了一会儿，"
     "身上那件新裁的墨绿旗袍忽然重了起来，箍在肋骨上，倒像是一副讲究的寿衣。\n\n"
     "楼下账房先生还在拨算盘，珠子撞得又脆又急，仿佛在替这桌凉透的酒席点卯。她听见后厨倒洗碗水的哗啦声，"
     "忽而觉得人这一辈子攒下的体面，原是经不起散席后这一盏惨白电灯照的。"),
    ("沉郁思辨样本", "文学散文",
     "病房走廊那盏应急灯总是绿莹莹的，夜里两点照在磨石子地上，像一层淌不干的积水。"
     "我推着轮椅来回碾过那块绿光，忽然明白所谓长大，不过是终于认清有些门推不开，你也不能再指望门后头有人替你开锁。\n\n"
     "护士站里的座机每隔半小时会轻响半声，像有人拿指甲盖敲玻璃。我数到第七声的时候，天边还没泛白，"
     "床头暖瓶塞子忽然松了，冒出一小股白气，转眼散在发冷的空气里。"),
    ("疏朗古意样本", "文学散文",
     "大雪落了三日，湖面竟未全封，只岸边结着薄冰。清早沿堤走去，不见行人，唯余枯荷折梗戳在雪里，"
     "远处断桥隐约一线灰影，风过处，雪末子簌簌坠进黑水，连声响都收得干干净净。\n\n"
     "行至孤山脚下，见一老者倚亭煮茶，泥炉里炭火正红。他未曾抬头，只随手添了一勺雪水，"
     "须臾壶嘴白烟直上，与漫天寒雾浑作一色，倒叫人分不清哪一缕是人间烟火。"),
]
for sp_name, sp_scene, sp_text in master_specimens:
    sp_res = scan.scan(sp_text, scene=sp_scene, with_craft=True)
    ok("P", "真实笔锋零误伤：" + sp_name,
       len(sp_res["issues"]) == 0
       and sp_res["craft"]["de_per_100"] <= 7.5
       and not sp_res["craft"]["four_char_streaks"]
       and not sp_res["craft"]["slop_names"],
       str({"issues": [i["id"] for i in sp_res["issues"]], "de": sp_res["craft"]["de_per_100"]}))

# ---------------------------------------------------------------- Q 汉语语感与声韵遥测 (--craft) (10)
heavy_de_txt = (
    "第一行交代时间地点。\n"
    "那个穿着洗得发白的旧蓝布衫的站在柜台里的老掌柜的算盘的木珠子响了。\n"
) * 3
c_de = scan.analyze_craft(heavy_de_txt)
ok("Q", "craft精准测出高的字密度(>7.5/百字)与高频的句行号",
   c_de["de_per_100"] > 7.5 and any(x["line"] == 2 and x["count"] >= 4 for x in c_de["heavy_de_lines"]))

lex_de_txt = "的确如此，我们的目的和合同标的都是有的，是的，账目清楚。"
c_lex = scan.analyze_craft(lex_de_txt)
ok("Q", "craft统计的字密度自动剔除的确/目的/标的/有的/是的",
   c_lex["de_count"] == 1, "got=%d" % c_lex["de_count"])

fc_txt = "开篇第一行正常推进。\n如今局势，风起云涌，波澜壮阔，气象万千，谁也看不清底牌。"
c_fc = scan.analyze_craft(fc_txt)
ok("Q", "craft精准定位四字格三连打行号",
   bool(c_fc["four_char_streaks"]) and c_fc["four_char_streaks"][0]["line"] == 2)

anaphora_txt = "街上热得发狂，处处干燥，处处烫手，处处憋闷，狗趴在地上喘气。"
ok("Q", "craft豁免刻意同头排比四字格(处处X/处处Y/处处Z)不误伤老舍式修辞",
   not scan.analyze_craft(anaphora_txt)["four_char_streaks"])

ee_txt = "第一行铺垫。\n门开了。灯灭了。人走了。"
c_ee = scan.analyze_craft(ee_txt)
ok("Q", "craft精准定位句尾三连同字撞韵",
   bool(c_ee["ending_echoes"]) and c_ee["ending_echoes"][0]["line"] == 2 and c_ee["ending_echoes"][0]["char"] == "了")

ne_txt = "窗外雨声不停。\n他仿佛听见脚步声，心里仿佛压了石头，连屋里的光也仿佛暗了下来。"
c_ne = scan.analyze_craft(ne_txt)
ok("Q", "craft精准定位惰性弱词撞车(仿佛×3)而不误伤核心名词复现(鸭蛋×4)",
   bool(c_ne["near_word_echoes"]) and c_ne["near_word_echoes"][0]["word"] == "仿佛"
   and not scan.analyze_craft("高邮鸭蛋油多，挑鸭蛋看壳色，吃鸭蛋要扎空头，这鸭蛋确实好。")["near_word_echoes"])

all_long_txt = ("清晨七点钟，检修工背着沉重的工具箱沿着铁梯爬上三号锅炉房顶层平台核对水压仪表读数。" * 7)
c_long = scan.analyze_craft(all_long_txt)
ok("Q", "craft精准识别全长句缺5-12字独立短句落锤(no_short_drop)",
   c_long["rhythm"]["no_short_drop"] is True
   and scan.analyze_craft("天黑了。风起来了。他把铁门锁好，顺着巷口慢慢往回走。灯还亮着。屋里暖和。灶上留着半锅粥。" * 2)["rhythm"]["no_short_drop"] is False)

ok("Q", "craft准确测出汉语活虚词密度差异(名家气口 > 零虚词枯句)",
   scan.analyze_craft("他倒也没恼，原是早就料到这步，偏偏又终究放不下，罢了，横竖明日再看。" * 2)["modal_per_k"] > 20.0
   and scan.analyze_craft("我们今天上午开会讨论项目进度，确定了三项具体任务和完成时间节点。" * 2)["modal_per_k"] == 0.0)

flat_txt = "".join(["他今天上午按时到达车间核对机器读数。"] * 14)
varied_txt = "天黑了。他在门口停了半晌，看着传达室玻璃里那张贴了七年、边角早已卷起发黄的旧排班表。他没进去。雨点敲在铁皮棚顶上，一声紧过一声，把整条巷子浇得透亮。" * 4
ok("Q", "craft识别全篇中段匀速平铺(flat_rhythm)与长短错落",
   scan.analyze_craft(flat_txt)["rhythm"]["flat_rhythm"] is True
   and scan.analyze_craft(varied_txt)["rhythm"]["flat_rhythm"] is False)

zone_doc = "\n".join([
    "清早八点，检修班把三号锅炉的水压表逐一核对了一遍，表针稳在绿区。",
    "仓库管理员顺手清点了过冬用的阀门备件，确认账实相符后锁上铁门。",
    "十点钟采购科送来新版报价单，纸页边角还沾着外面带来的湿冷霜气。",
    "第四行写这不是效率问题，而是制度问题。",
    "午后车间重新排了班次，老电工带两个新徒弟去西侧配电室换开关。",
    "下午三点院子里刮起北风，把墙角堆着的塑料薄膜吹得哗哗作响。",
    "财务室把上月电费底单装订成册，逐行核验了峰谷平三段计价明细。",
    "傍晚五点半交接班完毕，值夜班的师傅端着热茶巡了头一趟泵房。",
    "九点整厂区路灯准时亮起，大门口值班室的灯一直亮到次日天明。",
])
z_res = scan.scan(zone_doc, with_craft=True)
ok("Q", "craft准确归位问题至三段热区(中段三分之一)",
   z_res["craft"]["zone_heatmap"]["middle"] >= 1 and z_res["craft"]["zone_heatmap"]["opening"] == 0)

slop_name_doc = "陈默推开玻璃门，看见林婉坐在窗边没说话。陈默低头看表。"
c_sn = scan.analyze_craft(slop_name_doc)
ok("Q", "craft去重提示高频AI默认塑料人名",
   c_sn["slop_names"] == ["林婉", "陈默"])

rendered_craft = scan.render(z_res)
ok("Q", "scan.render启用--craft后正常渲染语感遥测区块",
   "【汉语语感与声韵遥测】" in rendered_craft and "「的」字密度" in rendered_craft)

with tempfile.TemporaryDirectory() as td_lc:
    lc_f = os.path.join(td_lc, "draft.md")
    with open(lc_f, "w", encoding="utf-8", newline="\n") as f:
        f.write(master_specimens[0][2])
    p_lc = subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "scripts", "loop.py"),
         lc_f, "--no-detect", "--no-profile", "--scene", "文学散文", "--craft", "--json"],
        capture_output=True, text=True, encoding="utf-8", timeout=15
    )
    lc_obj = json.loads(p_lc.stdout) if p_lc.returncode == 0 else {}
    ok("Q", "loop.py支持--scene与--craft透传并输出结构化语感遥测",
       p_lc.returncode == 0
       and lc_obj.get("scan", {}).get("metrics", {}).get("scene") == "文学散文"
       and "de_per_100" in lc_obj.get("scan", {}).get("craft", {}))

# ---------------------------------------------------------------- R v3.0 13×8正交矩阵、146维兼容与KATE短查询修复 (10)
ok("R", "kickoff升级覆盖13大核心场景与8系笔锋气格",
   len(kickoff.SCENES) >= 13 and len(kickoff.STYLES) >= 8)

p_chongdan = kickoff.build_kickoff_prompt("深秋旧菜场", scene="文学散文", style="冲淡烟火")
p_nongmo = kickoff.build_kickoff_prompt("深秋旧菜场", scene="文学散文", style="浓墨奇喻")
ok("R", "同一场景正交混搭不同笔锋产出截然不同的力学与微观切片",
   "冲淡烟火" in p_chongdan and "茨菰" in p_chongdan
   and "浓墨奇喻" in p_nongmo and "旗袍" in p_nongmo
   and p_chongdan != p_nongmo)

ok("R", "每个笔锋Prompt均内置走火入魔红线、高下微观对照与节奏呼吸配额",
   "走火入魔红线" in p_chongdan and "笔锋微观对照" in p_chongdan
   and "破壳毙套" in p_chongdan and "节奏与呼吸配额" in p_chongdan)

p_coach = kickoff.build_kickoff_prompt("我的大学记忆", scene="文学散文", mode="陪跑")
p_edit = kickoff.build_kickoff_prompt("我的大学记忆", scene="文学散文", mode="编辑")
ok("R", "kickoff三模式分别输出对应红线(创作四刀/编辑微创/陪跑禁替换)",
   "文学四刀精修" in p_chongdan and "微创手术" in p_edit and "严禁给出成句替换" in p_coach)

rc_list = subprocess.run(
    [sys.executable, os.path.join(ROOT_DIR, "scripts", "kickoff.py"), "--list"],
    capture_output=True, text=True, encoding="utf-8", timeout=15
)
ok("R", "kickoff --list正常列出全部13场景与8笔锋",
   rc_list.returncode == 0 and "非虚构特稿" in rc_list.stdout and "疏朗古意" in rc_list.stdout)

ok("R", "style_profile扩充汉语语气情态虚词至140+维",
   len(sp.FEATS) >= 140 and all(f in sp.FEATS for f in ("fw:倒是", "fw:罢了", "fw:终究", "fw:偏偏", "fw:原是")))

# 模拟旧版 124 维画像（向下兼容与 append 升级）
legacy_feats = sp.FEATS[:124]
legacy_vec1 = sp.vector(author_doc1, legacy_feats)
legacy_vec2 = sp.vector(author_doc2, legacy_feats)
legacy_mu = [(a + b) / 2.0 for a, b in zip(legacy_vec1, legacy_vec2)]
legacy_sd = [max(abs(a - b) / 2.0, 1e-6) for a, b in zip(legacy_vec1, legacy_vec2)]
legacy_prof = {
    "version": 2,
    "method": "Burrows Delta",
    "features": legacy_feats,
    "features_n": len(legacy_feats),
    "updated_at": "2026-10-31 00:00",
    "n": 2.0,
    "samples": {"files": 2, "chars": len(author_doc1) + len(author_doc2)},
    "mu": legacy_mu,
    "sd": legacy_sd,
    "within": {"mean": 0.5, "max": 0.8, "n": 1.0},
    "anchors": [
        {"src": "old1.txt", "chars": len(author_doc1), "z": sp.zscore(legacy_vec1, legacy_mu, legacy_sd), "text": author_doc1[:160]},
        {"src": "old2.txt", "chars": len(author_doc2), "z": sp.zscore(legacy_vec2, legacy_mu, legacy_sd), "text": author_doc2[:160]},
    ],
    "baseline": {"sent_mean": 20.0, "first_person": 2.0},
    "tolerance": 1.5,
    "s_tolerance": 2.5,
    "rules": {},
    "whitelist": [],
    "files": {},
}
d_leg, _, _ = sp.delta_of(author_t, legacy_prof)
en_leg = sp.envelope_entry(author_t, legacy_prof)
ok("R", "style_profile动态按画像features向量化，100%兼容旧版124维画像",
   isinstance(d_leg, float) and d_leg >= 0.0 and en_leg is not None)

with tempfile.TemporaryDirectory() as td_leg:
    lp = os.path.join(td_leg, "legacy.json")
    sp.save(legacy_prof, lp)
    new_f = os.path.join(td_leg, "new3.txt")
    with open(new_f, "w", encoding="utf-8", newline="\n") as f:
        f.write(master_specimens[0][2])
    rc_app = sp.build([new_f], append=True, store=lp, min_chars=50)
    up_prof = sp.load(lp)
    ok("R", "旧版124维画像增量append自动重投旧锚点并升级至最新维度",
       rc_app == 0 and up_prof["features_n"] == len(sp.FEATS)
       and all(len(a["z"]) == len(sp.FEATS) for a in up_prof["anchors"]))

# 短查询 KATE 修复测试：短主题按词法重合+中心锚点混合挑样，不被10字虚词稀疏噪声带偏
with tempfile.TemporaryDirectory() as td_kate:
    k_files = []
    k_docs = [
        ("market.txt", master_specimens[0][2]),
        ("banquet.txt", master_specimens[1][2]),
        ("hospital.txt", master_specimens[2][2]),
    ]
    for fn, content_ in k_docs:
        p_ = os.path.join(td_kate, fn)
        with open(p_, "w", encoding="utf-8", newline="\n") as f:
            f.write(content_)
        k_files.append(p_)
    kp = os.path.join(td_kate, "kate.json")
    sp.build(k_files, store=kp, min_chars=50)
    kprof = sp.load(kp)
    top_market = sp.select_exemplars(kprof, query_text="深秋菜场买茨菰炖五花肉", k=1)
    top_hosp = sp.select_exemplars(kprof, query_text="深夜病房走廊与轮椅", k=1)
    ok("R", "KATE短主题查询精准命中最相关旧稿样例而非虚词噪声失真",
       bool(top_market) and top_market[0]["src"] == "market.txt"
       and bool(top_hosp) and top_hosp[0]["src"] == "hospital.txt")
    ok("R", "style_profile descriptor表达DNA自动附带「的」字密度特征",
       "「的」字密度" in sp.descriptor(kprof))

# ---------------------------------------------------------------- S Skill 底层架构与运行时健壮性 (4)
k_scene_set = set(kickoff.SCENES.keys()) | set(kickoff.SCENE_ALIASES.keys())
s_scene_set = set(scan.SCENE_OVERRIDES.keys()) | set(scan.SCENE_ALIASES.keys())
ok("S", "kickoff.py与scan.py场景及全部别名100%同步无漂移",
   k_scene_set == s_scene_set, "diff=" + str(sorted(k_scene_set ^ s_scene_set)))

p_stdin = subprocess.run(
    [sys.executable, os.path.join(ROOT_DIR, "scripts", "scan.py"), "-", "--scene", "书评", "--craft", "--json", "--no-profile"],
    input="这不是效率问题，而是制度问题。\n\n老周核对了三遍账本。",
    capture_output=True, text=True, encoding="utf-8", timeout=15
)
stdin_obj = json.loads(p_stdin.stdout) if p_stdin.returncode == 0 else {}
ok("S", "scan.py支持'-'从stdin读多行UTF-8并准确解析别名场景(书评->杂文随笔)",
   p_stdin.returncode == 0
   and stdin_obj.get("metrics", {}).get("scene") == "杂文随笔"
   and any(i["id"] == "flip" for i in stdin_obj.get("issues", [])))

with tempfile.TemporaryDirectory() as td_wt:
    dst_wt = os.path.join(td_wt, "writing-loop")
    os.makedirs(os.path.join(dst_wt, "engine", "assets"), exist_ok=True)
    dummy_pt = os.path.join(dst_wt, "engine", "assets", "model_int4.pt")
    with open(dummy_pt, "wb") as f:
        f.write(b"FAKE_WEIGHT_BYTES_FOR_TEST")
    inst_mod.copy_skill(ROOT_DIR, dst_wt)
    ok("S", "install.py原地覆盖升级时自动保全已下载离线权重(.pt)",
       os.path.isfile(dummy_pt) and open(dummy_pt, "rb").read() == b"FAKE_WEIGHT_BYTES_FOR_TEST")

refs_on_disk = {"references/" + fn for fn in os.listdir(os.path.join(ROOT_DIR, "references")) if fn.endswith(".md")}
skill_ref_links = set(re.findall(r"\[[^\]]+\]\((references/[^)#]+)\)", skill_txt))
ok("S", "references/目录下全部文档均在SKILL.md有1-hop索引入口(零孤岛文件)",
   refs_on_disk == skill_ref_links, str(sorted(refs_on_disk ^ skill_ref_links)))

# ---------------------------------------------------------------- 汇总输出
print("\n" + "=" * 56)
print("writing-loop 3.1 测试汇总：通过 %d ／ 失败 %d ／ 合计 %d"
      % (len(PASS), len(FAIL), len(PASS) + len(FAIL)))
if FAIL:
    print("失败项：")
    for g, n, d in FAIL:
        print("  [%s] %s %s" % (g, n, ("(" + d + ")") if d else ""))
    sys.exit(1)
sys.exit(0)
