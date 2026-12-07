#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 faruheaisha
# SPDX-License-Identifier: GPL-3.0-only
"""writing-loop 机械扫描与汉语语感遥测器（v3.1：38词句+3段落规则 + 场景自适应 + 24篇名家校准--craft遥测）

每条规则标依据等级：
  paired    270 对同题同事实配对复测，双侧显著（lieflat RESEARCH.md / sepia）
  corpus    单侧语料频次统计，无人类对照（晓语口癖榜 / Humanizer）
  release   随模型版本变化，不是稳定特征（sepia style-pass §7）
  editorial 编辑经验与现代汉语规范，属文体或文字功底问题

四条跨项目收敛的判定纪律：
  1 单次命中不算信号，要聚类（sepia：one hit means nothing；S 级除外）
  2 结构指标的分母是同类元素总数，不是字数（lieflat 六次失误第 5 条）
  3 引号内、白名单内与 Markdown 非正文结构块不计入
  4 短文按双门判定，最小命中数与密度同时满足才报（oh-story 双门）

用法
  python scan.py 稿件.md [--scene 文学散文] [--craft] [--outline] [--json] [--whitelist 白名单.txt]
  python scan.py 稿件.docx --craft
  python scan.py --text "正文"
"""
import argparse
import bisect
import html
import json
import os
import re
import statistics
import sys
import zipfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

TH_PARA_ISO2 = 4.81     # 连续两句同构，每百段。人类 4.81 / AI 9.41
TH_PARA_ISO3 = 0.41     # 连续三句同构，每百段。人类 0.41 / AI 0.84
TH_ZERO_SUBJ = 0.14     # 段首零主语评论，占非首段百分比。人类 0.14 / AI 0.61
SHORT_TEXT = 500        # 低于此字数启用双门（最小命中数）

TEXT_EXT = (".md", ".txt", ".markdown")
DOCX_EXT = (".docx",)


def read_docx(path):
    """从 .docx 提取纯文本：解包 word/document.xml，保留段落与换行，反转义 XML 实体。"""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>|<w:br[^>]*/?>", "\n", xml)
    txt = html.unescape(re.sub(r"<[^>]+>", "", xml))
    txt = txt.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n{3,}", "\n\n", txt)


def read_text(path):
    """跨格式安全读取器：支持 .docx/.md/.txt，自动剥离文件首字节 UTF-8 BOM（保留正中零宽检测），回退 gb18030。"""
    if path.lower().endswith(DOCX_EXT):
        return read_docx(path)
    with open(path, "rb") as f:
        raw = f.read()
    # 仅剥离文件头首字节 UTF-8 BOM (EF BB BF)，正文中间夹带的 U+FEFF 仍保留供零宽作弊拦截
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("gb18030", errors="replace")
    return txt.replace("\r\n", "\n").replace("\r", "\n")


# min_hits: 双门的最小命中数。短文放大倍数，防小基数误报
RULES = [
    dict(id="flip", tier="S", basis="paired", name="翻案腔（不是A而是B/看似实则）",
         pat=r"(?:不是|并非|绝非|不在于|从来不是|远非|绝不只是)[^。！？；\n]{1,34}?(?:而是|而在于|恰恰是)|"
             r"与其说[^。！？；\n]{1,34}?(?:不如说|毋宁说)|"
             r"(?:不只是|不仅仅是|不光(?:是)?|不单(?:是)?)[^。！？；\n]{1,30}?(?:更是|而且是)|"
             r"(?:表面上看?|看似)[^。！？；\n]{1,28}?(?:实则|其实却|实际上却)",
         per_kilo=0, min_hits=1,
         advice="删掉否定或借势铺垫的一半，直接说正面或硬事实。若否定部分在纠正真实误解才保留。",
         src="lieflat 配对 δ+0.88/+0.72；晓语口癖榜第 1 位 688 次"),
    dict(id="escalate", tier="S", basis="corpus", name="递增对比（不仅…更…）",
         pat=r"不仅[^，。！？；\n]{1,30}[，]?(?:更|还)[^，。！？；\n]{1,20}(?:体现|作用|意味|在于|是)",
         per_kilo=0, min_hits=1, advice="两件事并列说清楚，不用递进造势。",
         src="晓语口癖榜第 10 位 66 次"),
    dict(id="opener", tier="S", basis="corpus", name="套话开头",
         pat=r"^(?:在当今社会|自古以来|众所周知|随着[^，。]{0,24}的(?:发展|进步|普及|推进|深化|加快)|近年来[，、])",
         per_kilo=0, min_hits=1, advice="首句直接进问题或场景，放入时间、地点、数字。",
         src="qiqing-liuyu；Humanizer-zh §4"),
    dict(id="closer", tier="S", basis="corpus", name="总结式收尾",
         pat=r"综上所述|总而言之|总的来说|归根结底|由此可见|不难看出|不难发现|"
             r"为[^，。]{0,12}(?:贡献|提供)[^，。]{0,8}(?:力量|动力|支撑)",
         per_kilo=0, min_hits=1,
         advice="结尾用动作、具体判断、母题回响或留白收住，不回头总结全文。",
         src="Humanizer-zh；novel-studio 章末禁区"),
    dict(id="triple", tier="S", basis="corpus", name="首先其次最后",
         pat=r"首先[，、][\s\S]{0,600}?其次[，、][\s\S]{0,600}?最后[，、]",
         per_kilo=0, min_hits=1, advice="按理由强弱排，不按序号排。",
         src="qiqing-liuyu；晓语口癖榜第 2 位"),
    dict(id="about_doc", tier="S", basis="corpus", name="写文档本身而非主题",
         pat=r"本文(?:将|拟|试图|旨在)|接下来(?:我们|本文)?(?:将)?(?:讨论|分析|介绍)|"
             r"下面(?:我们)?(?:来)?(?:看|讨论|分析)",
         per_kilo=0, min_hits=1, advice="直接说事，不要先说接下来要说什么。",
         src="blader/humanizer §25"),
    dict(id="disclaimer", tier="S", basis="corpus", name="知识边界免责语",
         pat=r"我(?:无法|不能)(?:确定|保证|核实)|仅供参考[，。]|请以(?:官方|实际)(?:为准|发布)",
         per_kilo=0, min_hits=1, advice="不确定就说不确定，不要用模板化免责句兜底。",
         src="blader/humanizer §23"),
    dict(id="idiom_misuse", tier="S", basis="editorial", name="成语高频误用",
         pat=r"昨日黄花|无时无刻(?:都在|都(?![不未没无]))|"
             r"(?:只能|可以|能够|足以|完全可以)望其项背|"
             r"炙手可热的[^，。！？\n]{0,8}(?:商品|产品|单品|爆款|车型|机型|楼盘|赛道)|"
             r"首当其冲(?:地)?(?:带领|引领|冲在|挑大梁|扛起)|"
             r"七月流火[^，。！？\n]{0,8}(?:酷暑|高温|骄阳|烈日|热浪|炎炎)",
         per_kilo=0, min_hits=1,
         advice="核准成语原义：作『明日黄花』；『无时无刻』须配『不』；『望其项背』只用于否定或反问；『炙手可热』指权势盛；『首当其冲』指最先受冲击；『七月流火』指暑退转凉。",
         src="Chengyu-Bench (arXiv:2506.18105)；章法与手法 §四.4"),

    dict(id="colon_hint", tier="A", basis="paired", name="提示语冒号（核心是/真相很残酷：）",
         pat=r"(?:核心|关键|本质|问题|答案|结论)(?:问题|点|区别|原因|矛盾|要害)?"
             r"(?:还|也)?(?:是|在于|就)[：:]|"
             r"(?:一句话|简单说|说白了)(?:总结|来说|概括)?[：:]|"
             r"(?:真相|答案|现实|道理|事实|结果|理由)(?:很|极其|非常)?(?:简单|残酷|清楚|明确|扎心|只有一个)[：:]",
         per_kilo=0.08, min_hits=2,
         advice="提示语冒号与金句断语冒号是强信号（人类 0.08、AI 0.29）。改成正常句子。",
         src="lieflat 配对 3.78×，人类两组均近零"),
    dict(id="colon_list", tier="A", basis="paired", name="空转句引列表",
         pat=r"[：:]\s*\n\s*(?:[-*•]|\d+[.、])",
         per_kilo=0.03, min_hits=1,
         advice="最强单条信号（人类 0.03、AI 0.29）。先写完那句话再决定要不要列表（公文/汇报/学术通过 --scene 豁免）。",
         src="lieflat 配对 9.38×"),
    dict(id="em_dash", tier="A", basis="release", name="破折号",
         pat=r"——|—{1,2}",
         per_kilo=2.0, min_hits=3,
         advice="按功能改：打断改动作或短句，拖长音改省略，插入说明改逗号。不要一律换句号。",
         src="sepia 分版本频次 GPT-4.1 10.62 / Opus 4.6 9.09 / GPT-5.4 1.43 / Llama 0.00，人类 3.23；lieflat 分模型 0.11 到 5.16"),
    dict(id="pseudo_lit", tier="A", basis="editorial", name="伪文学煽情与散文腔套话",
         pat=r"空气仿佛凝固|时间仿佛静止|世界(?:瞬间|突然)?安静了下来|"
             r"嘴角(?:勾起|扬起|泛起)一(?:抹|丝)[^，。！？\n]{0,8}(?:苦笑|弧度|笑意|冷笑|讥诮)|"
             r"眼底(?:闪过|掠过|浮现)一(?:丝|抹)|"
             r"心中(?:涌起|泛起|升起)一(?:阵|股)[^，。！？\n]{0,8}(?:酸楚|暖流|寒意|悸动|无名)|"
             r"某种(?:难以言说|说不清道不明|宿命般|奇异|莫名)的|"
             r"成了[^，。！？\n]{1,14}的(?:注脚|缩影|切片|写照)|"
             r"被[^，。！？\n]{1,10}裹挟着?|撕开(?:了)?一道(?:口子|裂缝)|"
             r"赋予(?:了)?[^，。！？\n]{1,10}(?:温度|灵魂|生命力)|"
             r"心灵最柔软的地方|与自己和解|眼里有光",
         per_kilo=0.6, min_hits=2,
         advice="大模型伪文学高频塑料句。删掉空泛情绪打包，改写具体材质、微弱环境声响或带身份惯性的反常小动作。",
         src="2025–2026 中文模型散文腔高频统计；语感与声韵 §二"),
    dict(id="meta_frame", tier="A", basis="corpus", name="自媒体分析镜头套话",
         pat=r"把时间线拉长|把镜头拉远|如果把视野拉大|跳出(?:来)?看|换个维度看|"
             r"这背后(?:隐藏着|折射出|反映出)|背后的底层逻辑|底层逻辑(?:是|在于)|"
             r"降维打击|认知升级|破局之道|终极答案|时代红利|情绪价值",
         per_kilo=0.6, min_hits=2,
         advice="直接摆时间跨度、直接写因果机制，不用导演调度语和营销黑话装高维。",
         src="新世代中文分析长文口癖聚类；规则-AB §三"),
    dict(id="md_bold_list", tier="A", basis="corpus", name="粗体标签清单模板",
         pat=r"(?m)^[ \t]*(?:[-*•]|\d+[.、])[ \t]+\*\*[^*\n]{2,20}\*\*[：:]",
         per_kilo=3.5, min_hits=4,
         advice="连续粗体标签条列是典型对话模型版式指纹。文学、散文与评论稿宜化入自然段落推进（实务/公文/学术 --scene 自动放宽）。",
         src="LLM Markdown 结构指纹；规则-AB §三"),
    dict(id="authority", tier="A", basis="corpus", name="借权威无出处",
         pat=r"(?:研究表明|数据显示|专家(?:指出|认为)|大量(?:研究|实践)(?:表明|证明)|"
             r"相关(?:研究|调查)(?:表明|显示))",
         per_kilo=0.3, min_hits=2,
         advice="给具体出处，或改成你自己的观察。无出处的研究表明是最常见的假权威。",
         src="blader/humanizer §17"),
    dict(id="essence", tier="A", basis="corpus", name="本质是",
         pat=r"本质(?:上)?(?:是|在于)|归根到底(?:是|在于)",
         per_kilo=1.0, min_hits=2, advice="直接说它是什么，不用更高层的抽象名词再解释一遍。",
         src="晓语口癖榜；blader/humanizer §3"),
    dict(id="only", tier="A", basis="corpus", name="唯一 / 只有一种",
         pat=r"唯一(?:的)?(?:办法|出路|选择|答案|标准|路径)|只有(?:一|这)种",
         per_kilo=1.0, min_hits=2, advice="给条件：在什么前提下这是最优解。",
         src="晓语口癖榜第 3、6 位；思辨 C11"),
    dict(id="either", tier="A", basis="corpus", name="要么…要么…",
         pat=r"要么[^，。！？；\n]{1,25}要么", per_kilo=0.5, min_hits=2,
         advice="列第三选项，说明前两个为什么不够。", src="Purdue either/or；思辨 C29"),
    dict(id="advice", tier="A", basis="corpus", name="我的建议是 / 记住",
         pat=r"我的建议是|建议(?:你|大家|各位)?直接|记住[，：:]", per_kilo=0.5, min_hits=2,
         advice="给建议带适用条件和不适用的情况。", src="晓语口癖榜第 7、12 位"),
    dict(id="evenif", tier="A", basis="corpus", name="就算…也…",
         pat=r"就算[^，。！？；\n]{1,25}也", per_kilo=0.5, min_hits=2,
         advice="具体让步加具体反驳。", src="晓语口癖榜第 13 位"),
    dict(id="whybecause", tier="A", basis="corpus", name="之所以…是因为…",
         pat=r"之所以[^，。！？；\n]{1,40}是因为", per_kilo=1.0, min_hits=2,
         advice="拆两句：先现象后原因。", src="晓语口癖榜第 16 位"),
    dict(id="frankly", tier="A", basis="corpus", name="说实话 / 说白了",
         pat=r"说实话|说白了|坦白说", per_kilo=1.0, min_hits=2,
         advice="整篇不超过一处。", src="晓语口癖榜第 1、17 位"),
    dict(id="inflated_sig", tier="A", basis="corpus", name="抬高意义（标志着/见证了）",
         pat=r"标志(?:着|性)|见证了|具有里程碑|开启(?:了)?新(?:的)?(?:篇章|阶段|局面)|"
             r"未来可期|前景广阔|彰显(?:了|出)|折射出|体现出[^，。！？；\n]{0,8}(?:重要性|价值|意义)|"
             r"画上(?:了)?(?:圆满的)?句号|注入(?:了)?(?:新|强劲)(?:的)?(?:动力|活力)",
         per_kilo=0.5, min_hits=2,
         advice="把意义删掉，只留事实，停在最后一个具体事实上。"
                "「标志着里程碑」这类话是把普通细节说成转折、证明或承诺。",
         src="blader/humanizer §13 inflated significance"),

    dict(id="abstract_pass", tier="B", basis="paired", name="过长前置定语",
         pat=r"[^，。！？；\n]{12,60}的[一-龥]{2,4}(?:是|在于|成为|意味着)",
         per_kilo=0.42, min_hits=2, advice="拆成两句，或把定语后置。",
         src="lieflat 配对收录，人类侧差 2.6 到 5.3 倍"),
    dict(id="whenthen", tier="B", basis="paired", name="当…时 / 在…的过程中",
         pat=r"当[^，。！？；\n]{2,20}时[，]|在[^，。！？；\n]{2,20}的过程中", per_kilo=0.26, min_hits=2,
         advice="改成具体时点，或直接删。", src="lieflat 配对收录"),
    dict(id="nominal", tier="B", basis="paired", name="抽象后缀词（性/化/度）",
         pat=r"[一-龥]{2}(?:性|化|度)(?:[，。、；])", per_kilo=4.0, min_hits=3,
         advice="AI 比人类多 1.6 倍，可删就删。",
         src="lieflat：改用抽象后缀词测才成立，动词名词化本身人类更多"),
    dict(id="dedede", tier="B", basis="paired", name="层叠的的",
         pat=r"(?<!目的)(?<!标的)的(?!确)[一-龥]{0,4}(?<!目的)(?<!标的)的(?!确)[一-龥]{0,4}(?<!目的)(?<!标的)的(?!确)",
         per_kilo=0.06, min_hits=1,
         advice="拆开长定语，注意别跨顿号误判正常并列。",
         src="lieflat 收紧后 0.06/千字"),
    dict(id="connector", tier="B", basis="paired", name="连接词密度",
         pat=r"此外|与此同时|另一方面|不仅如此|更重要的是|换言之|进而|从而",
         per_kilo=6.0, min_hits=3, advice="靠内容承接，不靠连接词铺路。",
         src="lieflat：衔接词总量 AI 14.4% / 人类 15.1% 无差异，只有堆叠才动"),
    dict(id="hedge_stack", tier="B", basis="corpus", name="软骨病对冲堆叠",
         pat=r"从某种意义上(?:说|讲|来看)|在某种程度上|某种程度上(?:说|讲)?|"
             r"某种意义上(?:说|讲)?|在一定程度上|客观来看|平心而论",
         per_kilo=1.5, min_hits=3,
         advice="连用对冲词显骑墙没底气。划清具体成立边界后直接下判断。",
         src="新世代说理长文对冲口癖；规则-AB §五"),
    dict(id="paren_aside", tier="B", basis="release", name="括号吐槽插入语堆叠",
         pat=r"[（(](?:或者说|至少|当然|其实|某种|换句话说|准确地说|严格来说|哪怕)[^）)\n]{2,36}[）)]",
         per_kilo=0.8, min_hits=2,
         advice="括号补充吐槽是近年大模型高频口癖，单处放行，聚类须删掉或揉进正常句子。",
         src="2025–2026 模型对话体插入语习惯；规则-AB §五"),
    dict(id="softadv", tier="B", basis="corpus", name="微微淡淡缓缓轻轻",
         pat=r"微微|淡淡|缓缓|轻轻|默默|静静", per_kilo=3.0, min_hits=3,
         advice="每千字超过 3 个再动。", src="novel-studio 阈值原文"),
    dict(id="onesent", tier="B", basis="corpus", name="单句成段（戏剧性碎片）",
         pat=r"(?m)^[^\n￭]{1,12}[。！？]\s*$",
         per_kilo=1.0, min_hits=3,
         advice="单句成段是制造停顿的手法，连用三次就成了节奏模板。合并其中一两句。",
         src="blader/humanizer §2"),
    dict(id="abstract_close", tier="B", basis="corpus", name="抽象概括式收束",
         pat=r"这一刻[^\n。！？]{0,24}(?:终于|才)(?:明白|意识到)|从这一刻开始|"
             r"(?:命运|宿命)[^\n。！？]{0,28}(?:齿轮|棋局|改写|推向|安排)|"
             r"前所未有的(?:决意|清醒|勇气|力量|信念)|才刚刚开始|全新的?开始",
         per_kilo=1.0, min_hits=2,
         advice="这是叙事文里最典型的机器收束。停在此刻的动作、对话或母题回响上，不要替读者总结意义。",
         src="oh-story abstract-summary-tic（七条正则，双门 3 次加每千字 4 次）"),
    dict(id="heading_echo", tier="B", basis="corpus", name="小标题在首句重复",
         pat=r"(?m)^#{1,6}[ \t]+(?:[一二三四五六七八九十\d]+[、.． \t]+)?([^\n#]{2,14}?)[ \t]*\n+(?:[^\n]{0,6})\1",
         per_kilo=0.2, min_hits=1,
         advice="删掉小标题下面那句重复标题的话，直接进内容。",
         src="blader/humanizer §24 heading repeated in first sentence"),
    dict(id="officialese", tier="B", basis="editorial", name="公文空转词",
         pat=r"协同发力|赋能|抓手|形成合力|高质量发展|深度融合|全面赋能|闭环管理|"
             r"持续发力|协同推进|聚焦主责主业|狠抓落实|对标对表|落地见效",
         per_kilo=1.0, min_hits=2,
         advice="换成谁在什么时间做了什么、花了多少、效果差多少。",
         src="编辑经验，非 AI 特征，属文体问题"),
    dict(id="dead_meta", tier="B", basis="editorial", name="塑料死喻堆叠",
         pat=r"时代的齿轮|命运的(?:齿轮|棋局)|心灵的(?:灯塔|港湾)|破茧成蝶|"
             r"双刃剑|硬币的两面|冰山一角|压死骆驼的最后一根稻草|多米诺骨牌|历史的车轮",
         per_kilo=0.5, min_hits=2,
         advice="死喻已被机器语料磨平。字面能说清就直说；真要用比喻，取手边具体器物或错层质地撞出活喻。",
         src="章法与手法 §三.2；Anthropic Mannered Prose"),
    dict(id="somatic_cliche", tier="B", basis="paired", name="生理情绪套话堆叠",
         pat=r"冷汗(?:浸透|涔涔|直冒|渗出)|心跳如(?:擂鼓|鼓)|瞳孔(?:骤缩|猛缩|微缩|地震)|"
             r"喉头(?:发紧|滚动|一紧)|泛起[^，。！？\n]{0,6}铁锈味|雪松(?:味|气息)|寒意从(?:脚底|脊背)",
         per_kilo=0.8, min_hits=2,
         advice="AI 写情绪 81% 堆生理反应（人类 38%）。删去套话，换带身份惯性的反常小动作或直白命名情绪。",
         src="sepia 配对实测；章法与手法 §二.1"),
    dict(id="hollow_verb", tier="B", basis="editorial", name="虚化动宾壳子",
         pat=r"实现了对[^，。！？\n]{1,14}的(?:突破|跨越|重构|升级|重塑)|"
             r"完成了(?:从[^，。！？\n]{1,16}的)?(?:蜕变|跃迁|闭环|转身)|"
             r"呈现出[^，。！？\n]{1,12}的(?:态势|格局|趋势|局面)|"
             r"构成了对[^，。！？\n]{1,12}的(?:挑战|威胁|冲击)",
         per_kilo=0.6, min_hits=2,
         advice="剥掉虚化动词加抽象名词的塑料壳，换单双音节及物实词（如砍掉、卡住、撬开、缩到）。",
         src="章法与手法 §一.3"),
]

# 场景自适应校准表：与 kickoff.py 13 大场景及全部别名 100% 同步，消除跨体裁误伤
SCENE_ALIASES = {
    "散文": "文学散文", "抒情散文": "文学散文", "回忆录": "文学散文", "游记": "文学散文",
    "随感": "文学散文", "文化散文": "文学散文",
    "小说": "白描叙事", "短篇小说": "白描叙事", "长篇小说": "白描叙事", "故事": "白描叙事",
    "特稿": "非虚构特稿", "人物特稿": "非虚构特稿", "深度报道": "非虚构特稿", "纪实": "非虚构特稿", "非虚构": "非虚构特稿",
    "修仙网文": "修仙玄幻", "网文": "修仙玄幻", "玄幻": "修仙玄幻", "武侠": "修仙玄幻", "奇幻": "修仙玄幻",
    "科幻": "硬核科幻", "世界观设定": "硬核科幻",
    "评论": "杂文随笔", "公众号": "杂文随笔", "书评": "杂文随笔", "影评": "杂文随笔", "时评": "杂文随笔",
    "论文": "学术驳论", "学术论文": "学术驳论", "实验报告": "学术驳论", "综述": "学术驳论",
    "工作总结": "管理汇报", "述职汇报": "管理汇报", "战略复盘": "管理汇报", "商业分析": "管理汇报", "简历": "管理汇报",
    "公文": "机关公文", "通知": "机关公文", "请示": "机关公文", "调研报告": "机关公文",
    "剧本": "影视短剧", "分镜脚本": "影视短剧", "话剧": "影视短剧", "短剧": "影视短剧",
    "口播": "口播脚本", "播客": "口播脚本",
    "商业文案": "品牌演讲", "品牌文案": "品牌演讲", "演讲稿": "品牌演讲", "发布会": "品牌演讲", "致词": "品牌演讲",
    "抽象幽默": "冷面幽默", "讽刺随笔": "冷面幽默", "黑色幽默": "冷面幽默",
}

_LITERARY_OVERRIDES = {
    "pseudo_lit": {"per_kilo": 0.4, "min_hits": 2},
    "md_bold_list": {"per_kilo": 0.5, "min_hits": 2},
    "somatic_cliche": {"per_kilo": 0.6, "min_hits": 2},
    "dead_meta": {"per_kilo": 0.4, "min_hits": 2},
}
_PRACTICAL_OVERRIDES = {
    "colon_list": {"exempt": True},
    "md_bold_list": {"exempt": True},
    "nominal": {"per_kilo": 8.0, "min_hits": 6},
}
_ORAL_OVERRIDES = {
    "onesent": {"exempt": True},
    "frankly": {"per_kilo": 3.0, "min_hits": 4},
    "colon_hint": {"per_kilo": 0.5, "min_hits": 3},
}
_ESSAY_OVERRIDES = {
    "meta_frame": {"per_kilo": 0.4, "min_hits": 2},
    "md_bold_list": {"per_kilo": 1.0, "min_hits": 2},
}

SCENE_OVERRIDES = {
    "白描叙事": _LITERARY_OVERRIDES,
    "文学散文": _LITERARY_OVERRIDES,
    "非虚构特稿": _LITERARY_OVERRIDES,
    "修仙玄幻": _LITERARY_OVERRIDES,
    "硬核科幻": _LITERARY_OVERRIDES,
    "冷面幽默": _LITERARY_OVERRIDES,
    "机关公文": _PRACTICAL_OVERRIDES,
    "管理汇报": _PRACTICAL_OVERRIDES,
    "学术驳论": _PRACTICAL_OVERRIDES,
    "口播脚本": _ORAL_OVERRIDES,
    "影视短剧": _ORAL_OVERRIDES,
    "杂文随笔": _ESSAY_OVERRIDES,
    "品牌演讲": _ESSAY_OVERRIDES,
}

_RULE_RE_CACHE = {}


def compiled_rule(rule):
    pat = rule["pat"]
    cre = _RULE_RE_CACHE.get(pat)
    if cre is None:
        cre = re.compile(pat, re.MULTILINE)
        _RULE_RE_CACHE[pat] = cre
    return cre


for _r in RULES:
    compiled_rule(_r)

BANNED_CHARS = {
    "\u180e": "蒙古文元音分隔符",
    "\u200b": "零宽空格",
    "\u200c": "零宽非连接符",
    "\u200d": "零宽连接符",
    "\u200e": "左至右标记",
    "\u200f": "右至左标记",
    "\u202a": "左至右嵌入",
    "\u202b": "右至左嵌入",
    "\u202c": "方向格式弹出符",
    "\u202d": "左至右覆盖",
    "\u202e": "右至左覆盖",
    "\u2060": "词连接符",
    "\u2061": "隐形函数应用符",
    "\u2062": "隐形乘号",
    "\u2063": "隐形分隔符",
    "\u2064": "隐形加号",
    "\ufeff": "零宽不换行空格",
}
SENT_SPLIT = re.compile(r"(?<=[。！？；\n])")
# 对抗防护：中文成对引号不跨空行吞段，ASCII 直引号不跨行，防止单处未闭合引号致盲全篇
QUOTE = re.compile(
    r"「(?:(?!\n[ \t]*\n)[^」]){0,2000}」"
    r"|“(?:(?!\n[ \t]*\n)[^”]){0,2000}”"
    r"|『(?:(?!\n[ \t]*\n)[^』]){0,2000}』"
    r"|\"[^\"\n]{0,600}\""
)
_NON_NL_RE = re.compile(r"[^\n]")
_MD_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n[\s\S]*?\n---[ \t]*(?=\n|$)")
_MD_FENCE_RE = re.compile(r"\x60{3}[\s\S]*?\x60{3}|~{3}[\s\S]*?~{3}")
_MD_INLINE_CODE_RE = re.compile(r"\x60[^\x60\n]{1,200}\x60")
_MD_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_MD_TABLE_ROW_RE = re.compile(r"(?m)^[ \t]*\|.*\|[ \t]*$")
_MD_HR_LINE_RE = re.compile(r"(?m)^[ \t]*(?:---+|\*\*\*+|___+)[ \t]*$")
_MD_HEADING_LINE_RE = re.compile(r"(?m)^[ \t]*#{1,6}[ \t]+[^\n]*$")
_MD_LINK_TARGET_RE = re.compile(r"(\[[^\]\n]+\])(\((?:https?://|mailto:|file://|\.?\.?/|#)[^)\n]{1,400}\))")
_MD_TRIGGER_CHARS = frozenset("#|`~<-]")

# 语感遥测正则（经跨时代 24 篇经典文学实测校准）
_DE_RE = re.compile(r"(?<!目)(?<!标)(?<!有)(?<!是)的(?!确)")
_FOUR_CHAR_STREAK_RE = re.compile(
    r"(?:^|[，、；。！？：\s])([一-龥]{4}[，、；][一-龥]{4}[，、；][一-龥]{4})(?=[，、；。！？：\s]|$)"
)
_SLOP_NAME_RE = re.compile(r"林婉|陈默|苏晴|顾言|沈砚|陆川|林深|江澄|苏晚|林默|顾北|沈清欢|程野|叶辰|顾沉")
# 惰性弱修饰/填充词：仅抓真正显水显飘的弱词近距撞车，绝不误伤名家复现核心名词或母题（如鸭蛋、饭粒、月亮）
_WEAK_ECHO_WORDS = (
    "一种", "某种", "仿佛", "似乎", "好像", "开始", "不断", "逐渐", "慢慢",
    "非常", "十分", "格外", "特别", "感到", "觉得", "依然", "仍然", "总是",
    "样子", "地方", "其实", "已经", "有些", "一丝", "一抹", "一阵",
)
# 带神情的汉语活虚词（实测：裸AI约 0/千字，现代经典约 5.8-10.4/千字）
_MODAL_PARTICLES = (
    "倒是", "偏偏", "居然", "竟然", "罢了", "而已", "终究", "大抵", "无非",
    "到底", "原是", "莫非", "未必", "何况", "况且", "反正", "横竖", "毕竟",
    "究竟", "却", "倒", "偏", "竟",
)
_LITERARY_SCENES = frozenset({"白描叙事", "文学散文", "非虚构特稿", "修仙玄幻", "硬核科幻", "冷面幽默", "杂文随笔"})

ZERO_SUBJ_OK = re.compile(
    r"^(?:这|那|它|其|此|该|因此|所以|但|而|于是|结果|最终|后来|"
    r"值得|进一步|此外|同时|另外|首先|其次|再次|总之|换言之|"
    r"从|对|关于|通过|由于|随着|就|至于|如果说|相比|相较于|按照|依据|针对)")
ZERO_COMMENT_PAT = re.compile(
    r"^(?:更|最|尤为|真正|同样|格外|尤其|特别)"
    r"(?:重要|关键|核心|致命|可怕|可贵|讽刺|吊诡|棘手|麻烦|遗憾)"
    r"的?(?:地方|问题|一点|之处)?(?:是|在于|莫过于)"
    r"|^(?:不可否认|不可忽视|不容忽视|不容置疑|显而易见|毫无疑问|毋庸置疑|不言而喻|"
    r"不得不承认|不得不说|需要指出|需要强调|需要警惕|值得警惕|令人担忧|耐人寻味|吊诡|讽刺|遗憾)"
    r"(?:的是|[，、])"
    r"|^(?:关键|要害|症结|难点|痛点|焦点|核心问题|问题)"
    r"(?:还|就|恰恰|正)?(?:在于|莫过于)"
)


def _blank_match(m):
    return _NON_NL_RE.sub("￭", m.group())


def _blank_link_target(m):
    return m.group(1) + _NON_NL_RE.sub("￭", m.group(2))


def mask_md_for_rules(text):
    """保换行等长遮罩块级非正文结构与链接 URL（保留锚文本与 # 标题供 heading_echo 检查）。"""
    if not any(ch in text for ch in _MD_TRIGGER_CHARS):
        return text
    out = _MD_FRONTMATTER_RE.sub(_blank_match, text)
    out = _MD_FENCE_RE.sub(_blank_match, out)
    out = _MD_HTML_COMMENT_RE.sub(_blank_match, out)
    out = _MD_TABLE_ROW_RE.sub(_blank_match, out)
    out = _MD_HR_LINE_RE.sub(_blank_match, out)
    if "](" in out:
        out = _MD_LINK_TARGET_RE.sub(_blank_link_target, out)
    return out


def strip_md_for_structure(text):
    """保换行遮罩全部非正文结构块（含 # 小标题），防止表格、代码与标题污染段落同构与文风统计。"""
    if not any(ch in text for ch in _MD_TRIGGER_CHARS):
        return text
    out = mask_md_for_rules(text)
    return _MD_HEADING_LINE_RE.sub(_blank_match, out)


def build_line_index(text):
    """构建 0-based 行首字符偏移索引，供 O(log N) 反查 1-based 行号。"""
    starts = [0]
    pos = text.find("\n")
    while pos != -1:
        starts.append(pos + 1)
        pos = text.find("\n", pos + 1)
    return starts


def offset_to_line(line_starts, offset):
    return bisect.bisect_right(line_starts, max(offset, 0))


def offset_span_to_lines(text, offset, length, line_starts=None):
    """把 (字符偏移, 长度) 映射为 1-based 闭区间 (起始行, 结束行)。"""
    ls = line_starts if line_starts is not None else build_line_index(text)
    end_off = max(offset, offset + max(length, 1) - 1)
    # 跳过段尾空白换行，避免结束行虚跨到下一空行
    while end_off > offset and end_off < len(text) and text[end_off] in ("\n", "\r", " ", "\t"):
        end_off -= 1
    return offset_to_line(ls, offset), offset_to_line(ls, end_off)


def _context_snippet(text, start, end, radius=16):
    ln_s = text.rfind("\n", 0, start)
    ln_s = 0 if ln_s == -1 else ln_s + 1
    ln_e = text.find("\n", end)
    ln_e = len(text) if ln_e == -1 else ln_e
    s = max(ln_s, start - radius)
    e = min(ln_e, end + radius)
    prefix = "…" if s > ln_s else ""
    suffix = "…" if e < ln_e else ""
    frag = text[s:e].replace("\n", " ").strip()
    if len(frag) > 44:
        frag = frag[:44] + "…"
    return prefix + frag + suffix


def split_sents(t):
    clean = t.replace("￭", "") if "￭" in t else t
    return [s.strip() for s in SENT_SPLIT.split(clean) if s.strip()]


def split_paras_with_lines(struct_text):
    """返回 [(1-based行号, 干净正文段), ...]，自动跳过被遮罩的表格、代码块、标题与空行。"""
    out = []
    for ln_no, raw_ln in enumerate(struct_text.splitlines(), 1):
        clean = raw_ln.replace("￭", "").strip() if "￭" in raw_ln else raw_ln.strip()
        if clean:
            out.append((ln_no, clean))
    return out


def split_paras(t):
    return [p for _, p in split_paras_with_lines(strip_md_for_structure(t))]


def extract_outline(text):
    """抽取全文正文段的首句大纲与中段三分之一区间（供 QUD 语篇骨架体检）。"""
    para_rows = split_paras_with_lines(strip_md_for_structure(text))
    n = len(para_rows)
    lo = (n // 3) + 1 if n >= 3 else 1
    hi = n - (n // 3) if n >= 3 else n
    items = []
    for idx, (ln_no, p) in enumerate(para_rows, 1):
        ps = split_sents(p)
        head = ps[0] if ps else p
        if len(head) > 48:
            head = head[:48] + "…"
        items.append({
            "para": idx,
            "line": ln_no,
            "chars": len(p),
            "in_mid_third": (lo <= idx <= hi) if n >= 3 else False,
            "head": head,
        })
    return {"total_paras": n, "mid_range": [lo, hi] if n >= 3 else [], "items": items}


def cv(v):
    if len(v) < 2:
        return None
    m = statistics.mean(v)
    return None if m == 0 else statistics.pstdev(v) / m


def mtld(tokens, threshold=0.72, min_len=10):
    if len(tokens) < min_len * 2:
        return None

    def f(seq):
        n_f, types, n = 0.0, set(), 0
        for tok in seq:
            n += 1
            types.add(tok)
            if len(types) <= n * threshold:
                n_f += 1
                types, n = set(), 0
        if n:
            partial = len(types) / n
            n_f += (1 - partial) / (1 - threshold) if partial < 1 else 0
        return n_f

    d = f(tokens) + f(tokens[::-1])
    return len(tokens) / (d / 2) if d else None


def mask(text, whitelist):
    """把 Markdown 非正文块、行内代码、引号内容与白名单词替换为等长占位符，严格保持字符偏移与行号不变。"""
    md_masked = mask_md_for_rules(text)
    if "`" in md_masked:
        md_masked = _MD_INLINE_CODE_RE.sub(_blank_match, md_masked)
    out = QUOTE.sub(_blank_match, md_masked)
    for w in whitelist:
        if w:
            out = out.replace(w, "￭" * len(w))
    return out


def _canon_scene(scene):
    if not scene:
        return None
    return SCENE_ALIASES.get(scene, scene)


def _effective_rule(rule, scene, profile):
    """综合场景自适应校准与个人画像基线，返回 (exempt, rate, min_hits, source)。"""
    ov = (SCENE_OVERRIDES.get(scene) or {}).get(rule["id"]) if scene else None
    if ov and ov.get("exempt"):
        return True, rule["per_kilo"], rule["min_hits"], "场景豁免"
    base_rate = ov["per_kilo"] if (ov and "per_kilo" in ov) else rule["per_kilo"]
    min_hits = ov["min_hits"] if (ov and "min_hits" in ov) else rule["min_hits"]
    source = "场景" if ov else "通用"
    if not profile:
        return False, base_rate, min_hits, source
    r = (profile.get("rules") or {}).get(rule["id"])
    if not r or not r.get("mean"):
        return False, base_rate, min_hits, source
    tol = profile.get("s_tolerance", 2.5) if rule["tier"] == "S" else profile.get("tolerance", 1.5)
    personal = r["mean"] * tol
    if personal > base_rate:
        return False, personal, min_hits, "个人"
    return False, base_rate, min_hits, source


def load_profile(path=None):
    default_dir = os.environ.get("WRITING_LOOP_HOME") or os.path.join(
        os.path.expanduser("~"), ".writing-loop", "profiles")
    p = os.path.expanduser(path) if path else os.path.join(default_dir, "self.json")
    if not os.path.isfile(p):
        legacy = os.path.join(os.path.expanduser("~"), ".workbuddy", "writing-loop", "profiles", "self.json")
        if os.path.isfile(legacy):
            p = legacy
        else:
            return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _is_parallel_anaphora(streak_text):
    """区分刻意排比复沓（如「处处干燥，处处烫手，处处憋闷」）与油滑四字格连打。"""
    parts = re.split(r"[，、；]", streak_text)
    if len(parts) < 3 or any(len(p) != 4 for p in parts[:3]):
        return False
    a, b, c = parts[0], parts[1], parts[2]
    if a[:2] == b[:2] == c[:2]:
        return True
    if a[0] == b[0] == c[0] and a[2] == b[2] == c[2]:
        return True
    return False


def analyze_craft(text, issues=None, samples=3, scene=None):
    """汉语语感与声韵遥测（v3.1 跨时代名家校准）：
    测「的」字密度、局部过密的句、四字格连打（豁免排比复沓）、句尾撞韵、惰性弱词撞车、
    活虚词密度、句势短长落差、MTLD 炫词提示、三段热区与塑料人名。
    """
    canon_sc = _canon_scene(scene)
    struct_clean = strip_md_for_structure(text)
    narr_masked = QUOTE.sub(_blank_match, struct_clean)
    prose_only = struct_clean.replace("￭", "")
    narr_only = narr_masked.replace("￭", "")

    han_count = sum(1 for ch in narr_only if "\u4e00" <= ch <= "\u9fa5")
    de_count = len(_DE_RE.findall(narr_only))
    de_per_100 = round(de_count / han_count * 100.0, 2) if han_count else 0.0
    if han_count < 80:
        de_level = "样本较短"
    elif de_per_100 <= 5.5:
        de_level = "清爽利落"
    elif de_per_100 <= 7.5:
        de_level = "正常偏密"
    else:
        de_level = "偏密（警惕翻译腔与长定语憋气）"

    heavy_de = []
    four_streaks = []
    ending_echoes = []
    near_echoes = []

    for ln_no, raw_ln in enumerate(narr_masked.splitlines(), 1):
        clean_ln = raw_ln.replace("￭", "").strip()
        if not clean_ln:
            continue
        # 1. 局部「的」字超密句（≥4 个「的」且句内「的」占汉字比例 ≥9%，避免误伤名家绵密长句）
        for s in split_sents(clean_ln):
            dc = len(_DE_RE.findall(s))
            s_han = sum(1 for ch in s if "\u4e00" <= ch <= "\u9fa5")
            if dc >= 4 and s_han > 0 and (dc / s_han) >= 0.09 and len(heavy_de) < samples:
                snip = (s[:40] + "…") if len(s) > 40 else s
                heavy_de.append({"line": ln_no, "count": dc, "snippet": snip})
        # 2. 四字格三连打（自动豁免「处处X，处处Y，处处Z」类刻意同头排比）
        for m in _FOUR_CHAR_STREAK_RE.finditer(clean_ln):
            st_txt = m.group(1)
            if not _is_parallel_anaphora(st_txt) and len(four_streaks) < samples:
                four_streaks.append({"line": ln_no, "snippet": st_txt})
        # 3. 句尾三连同字撞韵
        ps = split_sents(clean_ln)
        if len(ps) >= 3:
            end_chars = []
            for s in ps:
                st = s.rstrip("。！？；…—”」』)） ")
                end_chars.append(st[-1] if st and ("\u4e00" <= st[-1] <= "\u9fa5") else "")
            run = 1
            for i in range(1, len(end_chars)):
                if end_chars[i] and end_chars[i] == end_chars[i - 1]:
                    run += 1
                    if run == 3 and len(ending_echoes) < samples:
                        snip = (clean_ln[:38] + "…") if len(clean_ln) > 38 else clean_ln
                        ending_echoes.append({"line": ln_no, "char": end_chars[i], "snippet": snip})
                else:
                    run = 1
        # 4. 惰性弱词近距撞车（80 字窗口内同一弱填充/弱修饰词出现 ≥3 次，绝不误伤核心主题实词复现）
        if len(near_echoes) < samples and len(clean_ln) >= 20:
            for w in _WEAK_ECHO_WORDS:
                arr = []
                pos = clean_ln.find(w)
                while pos != -1:
                    arr.append(pos)
                    pos = clean_ln.find(w, pos + len(w))
                if len(arr) >= 3:
                    for k in range(len(arr) - 2):
                        if arr[k + 2] - arr[k] <= 80:
                            snip = clean_ln[max(0, arr[k] - 6):min(len(clean_ln), arr[k + 2] + 10)]
                            near_echoes.append({"line": ln_no, "word": w, "count": len(arr), "snippet": snip})
                            break
                if len(near_echoes) >= samples:
                    break

    # 5. 句势与段落呼吸分布（含缺短句落锤预警）
    sents = split_sents(prose_only)
    slens = [len(s) for s in sents]
    n_s = len(slens)
    if n_s:
        short_pct = round(sum(1 for x in slens if x <= 12) / n_s * 100.0, 1)
        mid_pct = round(sum(1 for x in slens if 13 <= x <= 28) / n_s * 100.0, 1)
        long_pct = round(sum(1 for x in slens if x >= 29) / n_s * 100.0, 1)
    else:
        short_pct = mid_pct = long_pct = 0.0
    paras = [p for _, p in split_paras_with_lines(struct_clean)]
    plens = [len(p) for p in paras]
    para_span = {
        "min": min(plens) if plens else 0,
        "median": round(statistics.median(plens), 1) if plens else 0,
        "max": max(plens) if plens else 0,
    }
    flat_rhythm = bool((n_s >= 12 and mid_pct >= 82.0) or (n_s >= 10 and long_pct >= 85.0))
    no_short_drop = bool(n_s >= 6 and len(prose_only.strip()) >= 150 and short_pct < 8.0 and long_pct >= 65.0)

    # 6. 汉语活虚词密度（每千字）与 MTLD 炫词提示
    kilo_narr = max(len(narr_only.strip()) / 1000.0, 0.001)
    mp_buf = narr_only
    mp_hits = 0
    for mw in _MODAL_PARTICLES:
        mc = mp_buf.count(mw)
        mp_hits += mc
        if len(mw) > 1 and mc:
            mp_buf = mp_buf.replace(mw, " ")
    modal_per_k = round(mp_hits / kilo_narr, 1) if han_count >= 40 else 0.0
    low_modal_hint = bool(canon_sc in _LITERARY_SCENES and han_count >= 250 and modal_per_k < 2.0)

    han_seq = [ch for ch in prose_only if "\u4e00" <= ch <= "\u9fa5"]
    mtld_val = mtld(han_seq)
    mtld_val = round(mtld_val, 1) if mtld_val else None
    high_mtld_hint = bool(
        canon_sc in {"白描叙事", "文学散文", "非虚构特稿"}
        and han_count >= 220
        and mtld_val is not None
        and mtld_val > 155.0
    )

    # 7. 三段问题热区（起段 / 中段三分之一 / 尾段）
    total_lines = max(text.count("\n") + 1, 1)
    z1 = total_lines / 3.0
    z2 = total_lines * 2.0 / 3.0
    zones = {"opening": 0, "middle": 0, "closing": 0}
    for it in (issues or []):
        locs = it.get("locations") or []
        for loc in locs:
            ln = loc.get("line", 0)
            if not ln:
                continue
            if ln <= z1:
                zones["opening"] += 1
            elif ln <= z2:
                zones["middle"] += 1
            else:
                zones["closing"] += 1

    # 8. 高频AI默认人名提示（去重列出）
    slop_names = sorted(set(_SLOP_NAME_RE.findall(prose_only)))

    return {
        "han_chars": han_count,
        "de_count": de_count,
        "de_per_100": de_per_100,
        "de_level": de_level,
        "heavy_de_lines": heavy_de,
        "four_char_streaks": four_streaks,
        "ending_echoes": ending_echoes,
        "near_word_echoes": near_echoes,
        "modal_per_k": modal_per_k,
        "low_modal_hint": low_modal_hint,
        "mtld": mtld_val,
        "high_mtld_hint": high_mtld_hint,
        "rhythm": {
            "short_pct": short_pct,
            "mid_pct": mid_pct,
            "long_pct": long_pct,
            "flat_rhythm": flat_rhythm,
            "no_short_drop": no_short_drop,
            "para_span": para_span,
        },
        "zone_heatmap": zones,
        "slop_names": slop_names,
    }


def render_craft(craft):
    r = craft["rhythm"]
    ps = r["para_span"]
    rhythm_warn = ""
    if r["flat_rhythm"]:
        rhythm_warn = "  ← 警惕：句势偏单调，缺长短蓄放"
    elif r.get("no_short_drop"):
        rhythm_warn = "  ← 提示：全篇缺 5-12 字独立短句落锤（现代经典短句常占 10%-25%）"
    L = [
        "【汉语语感与声韵遥测】",
        "  「的」字密度 %.2f/百汉字（%s，总 %d 处） ｜ 活虚词 %.1f/千字%s"
        % (craft["de_per_100"], craft["de_level"], craft["de_count"],
           craft.get("modal_per_k", 0.0),
           "（偏稀，可点染轻虚词防发木）" if craft.get("low_modal_hint") else ""),
        "  句势呼吸：短句(≤12字) %.1f%% ｜ 中句(13-28字) %.1f%% ｜ 长句(≥29字) %.1f%%%s"
        % (r["short_pct"], r["mid_pct"], r["long_pct"], rhythm_warn),
        "  段落跨度：最短 %d 字 ｜ 中位 %s 字 ｜ 最长 %d 字"
        % (ps["min"], ps["median"], ps["max"]),
    ]
    if craft.get("high_mtld_hint"):
        L.append("  词汇朴素度：MTLD %.1f 偏高，警惕 AI 同义词焦虑/炫词癖（现当代经典均值 88–113，核心实词宜大方复现）"
                 % craft["mtld"])
    z = craft["zone_heatmap"]
    if sum(z.values()) > 0:
        L.append("  问题热区：起段 %d 处 ｜ 中段三分之一 %d 处 ｜ 尾段 %d 处"
                 % (z["opening"], z["middle"], z["closing"]))
    if craft["heavy_de_lines"]:
        L.append("  高频「的」句：" + " ；".join(
            "[行%d](%d的) %s" % (x["line"], x["count"], x["snippet"]) for x in craft["heavy_de_lines"]))
    if craft["four_char_streaks"]:
        L.append("  四字格三连打：" + " ；".join(
            "[行%d] %s" % (x["line"], x["snippet"]) for x in craft["four_char_streaks"]))
    if craft["ending_echoes"]:
        L.append("  句尾三连撞韵：" + " ；".join(
            "[行%d](连落「%s」) %s" % (x["line"], x["char"], x["snippet"]) for x in craft["ending_echoes"]))
    if craft["near_word_echoes"]:
        L.append("  惰性弱词撞车：" + " ；".join(
            "[行%d](「%s」×%d) %s" % (x["line"], x["word"], x["count"], x["snippet"])
            for x in craft["near_word_echoes"]))
    if craft["slop_names"]:
        L.append("  默认人名提示：检出高频AI默认人名（%s），若非指定建议换更具地域与年代质感的名字"
                 % "、".join(craft["slop_names"]))
    return "\n".join(L)


def scan(text, samples=3, whitelist=None, profile=None, scene=None, with_craft=False):
    canon_sc = _canon_scene(scene)
    whitelist = [w.strip() for w in (whitelist or []) if w.strip() and not w.strip().startswith("#")]
    if profile:
        whitelist += [w for w in profile.get("whitelist", []) if w not in whitelist]

    md_rule_clean = mask_md_for_rules(text)
    struct_clean = strip_md_for_structure(text)
    prose_only = struct_clean.replace("￭", "")
    chars = len(prose_only.strip()) or len(text)
    kilo = max(chars / 1000.0, 0.001)
    short = chars < SHORT_TEXT
    rule_base = _MD_INLINE_CODE_RE.sub(_blank_match, md_rule_clean) if "`" in md_rule_clean else md_rule_clean
    masked = QUOTE.sub(_blank_match, rule_base)
    for w in whitelist:
        if w:
            masked = masked.replace(w, "￭" * len(w))

    line_starts = build_line_index(text)
    issues = []

    bad_locs = []
    bad_names = set()
    bad_total = 0
    for ch, cname in BANNED_CHARS.items():
        pos = text.find(ch)
        while pos != -1:
            bad_total += 1
            bad_names.add(cname)
            if len(bad_locs) < samples:
                ln = offset_to_line(line_starts, pos)
                bad_locs.append({"line": ln, "match": cname, "snippet": _context_snippet(text, pos, pos + 1)})
            pos = text.find(ch, pos + 1)
    if bad_names:
        issues.append(dict(id="zero_width", tier="X", basis="editorial",
                           name="检出零宽或隐形字符", hits=bad_total,
                           detail="、".join(sorted(bad_names)),
                           locations=bad_locs,
                           sample=["[行%d] %s" % (loc["line"], loc["snippet"]) for loc in bad_locs],
                           advice="立即删除。字符级作弊或方向控制符污染，编码转换即暴露。",
                           src="RAID homoglyph / Trojan Source 攻击一类"))

    for r in RULES:
        exempt, rate, min_hits, source = _effective_rule(r, canon_sc, profile)
        if exempt:
            continue
        cre = compiled_rule(r)
        matches = list(cre.finditer(masked))
        n = len(matches)
        if not n:
            continue
        allowed = rate * kilo
        by_density = n > allowed
        by_count = n >= min_hits
        if short and r["tier"] != "S":
            if not (by_density and by_count):
                continue
        elif not by_density:
            continue
        locs = []
        for m in matches[:samples]:
            ln = offset_to_line(line_starts, m.start())
            snip = _context_snippet(text, m.start(), m.end())
            locs.append({"line": ln, "match": m.group(), "snippet": snip})
        src_tag = ("，个人基线" if source == "个人" else ("，场景校准" if source == "场景" else ""))
        issues.append(dict(id=r["id"], tier=r["tier"], basis=r["basis"], name=r["name"],
                           hits=n,
                           limit=("0 处" if rate == 0 else
                                  "≤ %.1f 处（每千字 %.2f%s，最少命中 %d）"
                                  % (allowed, rate, src_tag, min_hits)),
                           baseline=source,
                           locations=locs,
                           sample=["[行%d] %s" % (loc["line"], loc["snippet"]) for loc in locs],
                           advice=r["advice"], src=r["src"]))

    para_rows = split_paras_with_lines(struct_clean)
    paras = [p for _, p in para_rows]
    sents = split_sents(prose_only)
    slen = [len(s) for s in sents]
    nonfirst = para_rows[1:]

    iso2 = iso3 = 0
    iso2_locs, iso3_locs = [], []
    for ln_no, p in para_rows:
        ps = split_sents(p)
        run = 1
        p_iso2 = p_iso3 = False
        for i in range(1, len(ps)):
            if abs(len(ps[i]) - len(ps[i - 1])) <= 2:
                run += 1
            else:
                if run == 2:
                    iso2 += 1
                    p_iso2 = True
                elif run >= 3:
                    iso3 += 1
                    p_iso3 = True
                run = 1
        if run == 2:
            iso2 += 1
            p_iso2 = True
        elif run >= 3:
            iso3 += 1
            p_iso3 = True
        p_snip = (p[:42] + "…") if len(p) > 42 else p
        if p_iso2 and len(iso2_locs) < samples:
            iso2_locs.append({"line": ln_no, "snippet": p_snip})
        if p_iso3 and len(iso3_locs) < samples:
            iso3_locs.append({"line": ln_no, "snippet": p_snip})

    if len(paras) >= 10:
        r2 = iso2 / len(paras) * 100
        r3 = iso3 / len(paras) * 100
        if r2 > TH_PARA_ISO2:
            issues.append(dict(id="iso2", tier="A", basis="paired", name="连续两句同构",
                               hits=iso2, limit="≤ %.1f 处/百段" % TH_PARA_ISO2,
                               detail="%.1f 处/百段（人类 4.81 / AI 9.41）" % r2,
                               locations=iso2_locs,
                               sample=["[行%d] %s" % (x["line"], x["snippet"]) for x in iso2_locs],
                               advice="合并相邻两句，或改其中一句的句式，不要只换词。",
                               src="lieflat 配对 1.96×"))
        if r3 > TH_PARA_ISO3:
            issues.append(dict(id="iso3", tier="A", basis="paired", name="连续三句同构",
                               hits=iso3, limit="≤ %.1f 处/百段" % TH_PARA_ISO3,
                               detail="%.1f 处/百段（人类 0.41 / AI 0.84）" % r3,
                               locations=iso3_locs,
                               sample=["[行%d] %s" % (x["line"], x["snippet"]) for x in iso3_locs],
                               advice="三连同构是最硬的段落级信号，整段重排。",
                               src="lieflat 配对 2.03×"))

    zs = 0
    zs_locs = []
    for ln_no, p in nonfirst:
        ps = split_sents(p)
        if not ps:
            continue
        head = ps[0]
        if len(head) >= 6 and not ZERO_SUBJ_OK.match(head) and ZERO_COMMENT_PAT.search(head):
            zs += 1
            if len(zs_locs) < samples:
                h_snip = (head[:42] + "…") if len(head) > 42 else head
                zs_locs.append({"line": ln_no, "snippet": h_snip})
    if len(nonfirst) >= 5:
        zr = zs / len(nonfirst) * 100
        if zr > TH_ZERO_SUBJ:
            issues.append(dict(id="zero_subj", tier="A", basis="paired", name="段首零主语评论",
                               hits=zs, limit="≤ %.2f%%" % TH_ZERO_SUBJ,
                               detail="%.2f%% 的非首段以无回指的评论句开头（人类 0.14 / AI 0.61）" % zr,
                               locations=zs_locs,
                               sample=["[行%d] %s" % (x["line"], x["snippet"]) for x in zs_locs],
                               advice="补一个「这」或「那」把回指接上，或删掉这句评论。",
                               src="lieflat 配对 4.38×，最稳的段落级信号"))

    prose_no_quote = QUOTE.sub("", prose_only)
    metrics = dict(chars=chars, raw_chars=len(text), sentences=len(sents), paragraphs=len(paras),
                   sent_mean=round(statistics.mean(slen), 1) if slen else None,
                   sent_cv=round(cv(slen), 3) if cv(slen) else None,
                   first_person=len(re.findall(r"我|咱们", prose_no_quote)),
                   masked_quotes=len(QUOTE.findall(md_rule_clean)),
                   whitelist_hits=len(whitelist),
                   scene=canon_sc)
    han_chars = [ch for ch in prose_only if "\u4e00" <= ch <= "\u9fa5"]
    m = mtld(han_chars)
    if m:
        metrics["mtld"] = round(m, 1)

    order = {"X": 0, "S": 1, "A": 2, "B": 3}
    issues.sort(key=lambda x: (order.get(x["tier"], 9), -x.get("hits", 0)))
    res = dict(metrics=metrics, issues=issues, note=NOTE)
    if with_craft:
        res["craft"] = analyze_craft(text, issues=issues, samples=samples, scene=canon_sc)
    return res


NOTE = ("以下指标配对实测与人类无差异或方向相反，本扫描器不作为问题报出："
        "句长变异系数、相邻句长差、段落长度均匀度、句内排比（人类更多）、比喻密度（人类 2.4×）、"
        "正文问句（人类 17×）、正文序数词、被动句、进行加动词、被字句、值得注意的是、"
        "问句小标题、案例凑三个、标点密度、段落平均长度。依据见各规则的 src 字段。")


def render_outline(outline):
    L = ["【首句大纲与中段体检】（共 %d 正文段%s）"
         % (outline["total_paras"],
            ("，★ 标示中段三分之一区间：第 %d–%d 段" % tuple(outline["mid_range"]))
            if outline["mid_range"] else "")]
    for it in outline["items"]:
        mark = "★" if it["in_mid_third"] else " "
        L.append(" %s[段%d:行%d] (%d字) %s"
                 % (mark, it["para"], it["line"], it["chars"], it["head"]))
    return "\n".join(L)


def render(res, outline=None):
    m, iss = res["metrics"], res["issues"]
    sc_lbl = (" ｜ 场景 %s" % m["scene"]) if m.get("scene") else ""
    L = ["正文字数 %d ｜ 句 %d ｜ 正文段 %d ｜ 引号豁免 %d 段 ｜ 白名单 %d 词%s"
         % (m["chars"], m["sentences"], m["paragraphs"],
            m["masked_quotes"], m["whitelist_hits"], sc_lbl),
         "句长均值 %s ｜ 变异系数 %s（仅参考）｜ 第一人称 %d 处"
         % (m["sent_mean"], m["sent_cv"], m["first_person"])]
    if m.get("mtld"):
        L[1] += " ｜ MTLD %s" % m["mtld"]
    L.append("")
    if not iss:
        L.append("机械层零命中。")
    else:
        tn = {"X": "违规", "S": "必改", "A": "建议改", "B": "弱信号"}
        cur = None
        for it in iss:
            if it["tier"] != cur:
                cur = it["tier"]
                L.append("【%s】" % tn[cur])
            L.append("  %-28s 命中 %-3s ｜ %s ｜ 依据 %s"
                     % (it["name"], it["hits"], it.get("limit", ""), it.get("basis", "")))
            if it.get("detail"):
                L.append("      " + it["detail"])
            if it.get("sample"):
                L.append("      定位：%s" % " ；".join(str(s)[:58] for s in it["sample"]))
            L.append("      改法：%s" % it["advice"])
    if res.get("craft") is not None:
        L += ["", render_craft(res["craft"])]
    if outline is not None:
        L += ["", render_outline(outline)]
    L += ["", "说明：" + res["note"]]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="writing-loop 机械扫描与语感遥测器")
    ap.add_argument("file", nargs="?", help="待检稿件路径，或传 '-' 从 stdin 读取 UTF-8 正文")
    ap.add_argument("--text", default=None)
    ap.add_argument("--scene", default=None, help="场景名称（启用场景自适应阈值校准，如 文学散文/机关公文/口播脚本）")
    ap.add_argument("--craft", action="store_true", help="附加输出汉语语感与声韵遥测（的字密度/四字格/撞韵/活虚词/呼吸/热区）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--outline", action="store_true", help="附加输出各正文段的首句大纲与中段区间")
    ap.add_argument("--whitelist", default=None, help="白名单文件，一行一个词，命中不计")
    ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--profile", default=None, help="文风画像 JSON，缺省读 ~/.writing-loop/profiles/self.json")
    ap.add_argument("--no-profile", action="store_true", help="忽略个人画像，只用通用阈值")
    a = ap.parse_args()
    if a.text is not None:
        text = a.text.lstrip("\ufeff")
    elif a.file == "-":
        try:
            sys.stdin.reconfigure(encoding="utf-8")
        except Exception:
            pass
        text = sys.stdin.read().lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    elif a.file:
        fp = os.path.expanduser(a.file)
        if not os.path.isfile(fp):
            sys.stderr.write("文件不存在：%s\n" % a.file)
            sys.exit(2)
        text = read_text(fp)
    else:
        ap.error("需要文件路径、'-'（stdin）或 --text")
    if not text.strip():
        sys.stderr.write("文本为空\n")
        sys.exit(2)
    wl = []
    if a.whitelist:
        wp = os.path.expanduser(a.whitelist)
        if not os.path.isfile(wp):
            sys.stderr.write("白名单文件不存在：%s\n" % a.whitelist)
            sys.exit(2)
        wl = read_text(wp).splitlines()
    prof = None if a.no_profile else load_profile(a.profile)
    res = scan(text, a.samples, wl, prof, scene=a.scene, with_craft=a.craft)
    res["profile_used"] = bool(prof)
    ol = extract_outline(text) if a.outline else None
    if ol is not None:
        res["outline"] = ol
    sys.stdout.write(json.dumps(res, ensure_ascii=False, indent=2) + "\n"
                     if a.json else render(res, outline=ol) + "\n")


if __name__ == "__main__":
    main()
