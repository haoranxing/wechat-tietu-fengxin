#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
skill创作者：冯新  VX:fx829999

从分镜数据批量生成公众号教程贴图的 prompt 文件。

输入：一个 JSON 文件，结构见 references/page-blueprint.md 和下方 EXAMPLE。
输出：每个步骤一个 prompt 文件 + 一个批量文件（每行一条，供 generate.py 使用）。

内置双风格前缀（现代圆润 / 复古手绘）与踩坑规避文字（方位写死、两字短词、
序号方块强调、正文禁英文词），无需每次手写。

用法：
  python gen_prompts.py storyboard.json --style modern --out ./output
  python gen_prompts.py storyboard.json --style retro  --out ./output
"""

import argparse
import json
import os
import sys

MODERN_PREFIX = (
    "保留参考图的整体视觉风格与配色家族：现代柔和扁平插画风，圆润亲和有呼吸感；"
    "米白渐变背景带暖色光晕与细腻纸纹；主色藏青蓝 #1E3A5F，强调色暖橙 #F28C28；"
    "浅蓝灰辅助卡片底；白色大圆角卡片带柔和漫射阴影与轻微浮起感；胶囊形圆角条块；"
    "圆润曲线箭头与暖橙圆点节点；图标为圆润扁平插画风格；中文圆润现代字体。"
    "仅替换页面内容为以下内容，保持与参考图一致的版式语言、卡片圆角、阴影、线宽和留白。"
)

RETRO_PREFIX = (
    "参考图的视觉风格：复古扁平知识卡片风，美式复古工具手册气质。"
    "做旧米白纸张底色带轻微纤维纹理，主色深墨绿 #2E5E4A，强调色砖橙 #C1502E，"
    "辅助浅灰米色卡片底。图标为双色手绘线稿风格——深墨绿描边线条，砖橙局部填充，"
    "带轻微手绘不规则感，非几何矢量。卡片为中等圆角矩形，细墨绿描边，轻微阴影，"
    "规整网格排列。标题为粗黑中文大字，说明文字为常规中文。底部胶囊形圆角标签，"
    "墨绿底白字。整体克制、复古、有手工质感，像老式工具书的信息图。"
    "严格保留上述复古视觉风格，只替换内容。"
)

COMMON_END = (
    "\n所有中文清晰完整、无缺字断行乱码；字号层级分明；卡片对齐，间距均匀，"
    "留白充足，装饰不遮挡文字。\n\n"
    "禁止：不出现英文杂词、乱码、伪文字、伪按钮、伪菜单；"
    "不出现水印、账号名、二维码、第三方品牌标识；不拉伸变形；"
    "不添加未经确认的事实；不使用绝对化夸大表述。"
)

OVERVIEW_HEADER = "竖版教程信息图总览页，手机阅读，3:4 竖版。\n\n"
INNER_HEADER = "竖版教程信息图内页，手机阅读，3:4 竖版。\n\n"

# 方位写死（防 4/6 对调）
POSITION_BLOCK = (
    "六张卡片的固定空间方位必须严格遵守，按顺时针方向从左上开始排列，箭头按顺时针依次连接：\n"
    "左上卡片：① {s1}\n顶部中间卡片：② {s2}\n右上卡片：③ {s3}\n"
    "右下卡片：④ {s4}\n底部中间卡片：⑤ {s5}\n左下卡片：⑥ {s6}\n"
    "④必须在右下、⑥必须在左下，绝对不可互换位置。\n"
)


EXAMPLE = {
    "topic": "6步闭环打造变现型个人IP",
    "steps": ["定位定人设", "建产品MVP", "做内容引流", "建私域沉淀", "促转化成交", "做复购裂变"],
    "phases": ["定位期", "增长期", "变现期"],
    "subtitle": "从定位到复购，一套可落地的个人IP变现路径",
    "overview_tip": "先定位，再产品；先引流，再成交；先交付，再复购——六步成环，持续迭代。",
    "inner_pages": [
        {
            "title": "定位定人设",
            "step_label": "第 1 步 / 定位期",
            "subtitle": "找到你的差异化坐标",
            "actions": [
                ["差异化定位", "指南针", "找到别人做不了或不愿做的交叉点，避开同质化红海。"],
                ["目标人群", "靶心", "写清一个具体的人——年龄、职业、痛点、付费能力。"],
                ["人设标签", "标签牌", "提炼 3 个关键词，让别人一句话就能记住并转述你。"],
            ],
            "diagram_label": "定位坐标",
            "diagram": "一个定位坐标图，横轴标注擅长、纵轴标注需求，中心一个高亮交点，交点旁一个简洁人物头像和三个圆角标签胶囊；只画结构示意，不出现伪按钮伪菜单。",
            "instruction": "你现在是一名个人IP定位顾问。请根据我的情况帮我做定位诊断：我的职业是【填写职业】，擅长【填写3项技能】，目标客户是【填写人群】。请输出：① 3个差异化定位方向；② 每个方向的目标人群画像；③ 每个方向的3个人设标签关键词。不要编造我没有的经历，不确定的先向我提问。",
            "tip": "先定位，再人设；先画准人群，再设计标签。",
        }
    ],
}


def build_overview(data, prefix, style):
    s = data["steps"]
    pos = POSITION_BLOCK.format(s1=s[0], s2=s[1], s3=s[2], s4=s[3], s5=s[4], s6=s[5])
    fields = "\n".join(
        f"{i+1} {name}（图标：两字短词）：差异化定位 / 目标人群 / 人设标签"
        for i, name in enumerate(s)
    )
    phases = " / ".join(f"{i+1} {p}" for i, p in enumerate(data["phases"]))
    label_color = "藏青蓝" if style == "modern" else "墨绿"
    accent = "暖橙" if style == "modern" else "砖橙"
    return (
        prefix + "\n\n" + OVERVIEW_HEADER
        + f'顶部粗黑大标题"{data["topic"]}"，下方{accent}色副标题条"{data["subtitle"]}"。\n\n'
        + f'标题下方思路条：左侧{label_color}胶囊标签"三阶段"，中间圆角方框"输入 → 方法"与箭头，右侧胶囊编号"{phases}"。\n\n'
        + f'画面中央一个环形闭环图（六段箭头首尾相连，节点为{accent}圆点）。四周均匀分布六张卡片，'
        + f'每张含{accent}圆角方块序号、{label_color}小标题、三行简短中文要点，每张卡片顶部一个图标。\n'
        + pos + "\n"
        + f'下方阶段对照表：{phases}与主要内容对照，行间细线分隔。\n\n'
        + f'最底部{label_color}通栏提示条，左侧白色对勾图标，中文"{data["overview_tip"]}"。\n'
        + COMMON_END
    )


def build_inner(page, prefix, style):
    label_color = "藏青蓝" if style == "modern" else "墨绿"
    accent = "暖橙" if style == "modern" else "砖橙"
    card_desc = (
        "白色大圆角卡片带柔和漫射阴影" if style == "modern"
        else "白色中等圆角卡片、细墨绿描边、轻微阴影"
    )
    icon_desc = (
        "圆润扁平插画图标" if style == "modern"
        else "双色手绘线稿图标（墨绿描边 + 砖橙填充）"
    )
    arrow_desc = (
        f"{accent}圆润曲线箭头" if style == "modern" else f"{accent}箭头"
    )
    acts = "\n".join(
        f"{i+1} {name}（图标：{icon}）：{desc}"
        for i, (name, icon, desc) in enumerate(page["actions"])
    )
    return (
        prefix + "\n\n" + INNER_HEADER
        + f'顶部小圆角胶囊标签"{page["step_label"]}"，下方{label_color}粗体大标题"{page["title"]}"，'
        + f'再下方{accent}胶囊形副标题条"{page["subtitle"]}"。\n\n'
        + f'上半部分"三个关键动作"{label_color}圆角标签，三张{card_desc}纵向排列，'
        + f'每张卡片左上必须有一个{accent}圆角方块序号（分别写1、2、3，必须清晰可见）、'
        + f'{label_color}小标题和两行中文说明，每张卡片顶部一个{icon_desc}：\n{acts}\n\n'
        + f'中部"{page["diagram_label"]}"{label_color}圆角标签：{page["diagram"]}示意，'
        + f'环节用{arrow_desc}连接，节点文字用两字短词。\n\n'
        + f'下部"复制指令"{accent}圆角标签，{label_color}描边大圆角指令框，'
        + f'框内黑色中文完整话术："{page["instruction"]}"\n\n'
        + f'最底部{accent}胶囊形通栏提示条，左侧白色对勾图标，中文"{page["tip"]}"。\n'
        + COMMON_END
    )


def main():
    ap = argparse.ArgumentParser(description="从分镜数据批量生成贴图 prompt")
    ap.add_argument("storyboard", help="分镜 JSON 文件路径")
    ap.add_argument("--style", choices=["modern", "retro"], default="modern")
    ap.add_argument("--out", default="./prompts", help="输出目录")
    args = ap.parse_args()

    with open(args.storyboard, encoding="utf-8") as f:
        data = json.load(f)
    prefix = MODERN_PREFIX if args.style == "modern" else RETRO_PREFIX
    os.makedirs(args.out, exist_ok=True)

    prompts = [("01_总览页", build_overview(data, prefix, args.style))]
    for i, page in enumerate(data["inner_pages"], 2):
        prompts.append((f"{i:02d}_{page['title']}", build_inner(page, prefix, args.style)))

    batch = os.path.join(args.out, "batch.txt")
    with open(batch, "w", encoding="utf-8") as bf:
        for name, text in prompts:
            with open(os.path.join(args.out, name + "_prompt.txt"), "w", encoding="utf-8") as pf:
                pf.write(text)
            bf.write(" ".join(text.split()) + "\n")
    print(f"已生成 {len(prompts)} 条 prompt，批量文件：{batch}")


if __name__ == "__main__":
    main()
