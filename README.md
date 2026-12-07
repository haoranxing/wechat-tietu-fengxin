# wechat-tietu-fengxin

> skill创作者：冯新  VX:fx829999

冯新的公众号教程贴图工作流 Skill。把一个方法论、工具流程或从 0 到 1 的步骤，做成一套风格统一的竖版公众号教程信息贴图（1 张总览 + 6-9 张内页）。产物为纯图，不是 HTML 长页。

## 能做什么

- 两种视觉风格：**现代圆润版**（藏青蓝 #1E3A5F + 暖橙 #F28C28）与 **复古手绘版**（墨绿 #2E5E4A + 砖橙 #C1502E）
- 多引擎生图：`agnes` / `openai` / `custom` / `auto`，默认自动探测，不绑定特定厂商
- 内置实测踩坑规避：示意图标签两字化、总览页方位写死、序号方块强调、prompt 正文禁英文词
- 逐张质检 + 归档交付清单

## 安装

把本仓库整个目录下载（Code → Download ZIP 或 `git clone`），放到 WorkBuddy 的用户级 skills 目录：

```
C:\Users\<你的用户名>\.workbuddy\skills\wechat-tietu-fengxin\
```

即目录结构为：

```
.workbuddy/skills/wechat-tietu-fengxin/
├── SKILL.md
├── README.md
├── references/
│   ├── page-blueprint.md
│   ├── modern-style.md
│   ├── retro-style.md
│   ├── pitfalls.md
│   └── quality-checklist.md
└── scripts/
    ├── generate.py
    ├── gen_prompts.py
    └── example_storyboard.json
```

放好后**新开一个会话**即可通过自然语言触发，例如：

> 用 wechat-tietu-fengxin 做一套公众号贴图，主题是XXX，复古风

## 生图引擎配置（可选）

`scripts/generate.py` 默认 `auto` 按凭据探测。按需设置环境变量：

| 引擎 | 环境变量 |
|---|---|
| Agnes AI | `AGNES_API_KEY`（可选 `AGNES_IMAGE_MODEL`） |
| OpenAI 兼容 | `OPENAI_API_KEY`（可选 `OPENAI_BASE_URL` / `OPENAI_IMAGE_MODEL`） |
| 自定义接口 | `IMAGE_API_ENDPOINT` + `IMAGE_API_KEY`（可选 `IMAGE_MODEL` / `IMAGE_API_STYLE`） |

查看当前可用引擎：

```bash
python scripts/generate.py --list-engines
```

若当前会话本身有内置图像生成工具，可优先用工具直接按 prompt 生成，无需配置以上环境变量。

## 目录说明

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 主文档：6 步工作流、双风格选择、关键原则 |
| `references/page-blueprint.md` | 分镜骨架、总览页六卡片方位、内页结构、指令框规范 |
| `references/modern-style.md` | 现代圆润版视觉锚定 + prompt 前缀 |
| `references/retro-style.md` | 复古手绘版视觉锚定 + prompt 前缀 |
| `references/pitfalls.md` | 实测踩坑与规避（生成前必读） |
| `references/quality-checklist.md` | 逐张质检清单 |
| `scripts/gen_prompts.py` | 从分镜 JSON 批量生成 prompt |
| `scripts/generate.py` | 多引擎文生图/图生图调用（单张/批量） |
| `scripts/example_storyboard.json` | 示例分镜数据 |

---

skill创作者：冯新  VX:fx829999
