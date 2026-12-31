<p align="center">
  <img src="./docs/assets/hippo.png" alt="PostAll" width="180" height="180">
</p>

<h1 align="center">PostAll</h1>

<p align="center">
  <b>能给自己打分的内容生成流水线。</b><br>
  <i>Built by builders for all.</i>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.9+-blue.svg" alt="Python 3.9+"></a>
</p>

<p align="center">
  <a href="https://postall.live/">官网</a> ·
  <a href="https://postall.live/evidence/">生产实时记录</a> ·
  <a href="./README.md">English</a>
</p>

---

PostAll 是一个完整的内容自动化流水线：从你的品牌指南和选题策略出发，多模型生成平台化文案，AI Director 用多个维度给每一稿打分，达不到 threshold 的退回重写，只有过关的才发到 Twitter/X / LinkedIn / Instagram / Threads / 小红书 等平台。

## 🎯 工作流程

### 端到端内容自动化
![PostAll 工作流](https://postall.live/assets/hero/01_workflow.jpg)

### 一次配置，持续自动化
![一次配置](https://postall.live/assets/hero/02_setup.jpg)
只需配置一次品牌信息，AI 自动处理后续所有工作。

### AI 内容总监审核系统
![Director 审核](https://postall.live/assets/hero/03_director.jpg)
自动进行品牌一致性检查、事实核查、平台最佳实践审核。

### 智能图片生成
![图片生成](https://postall.live/assets/hero/04_images.jpg)
自动生成各平台优化尺寸的配图。推荐使用 Gemini Pro 3。

### 自动排期与发布
![自动发布](https://postall.live/assets/hero/05_publish.jpg)
AI 安排最佳发布时间并自动发布，无需手动拖拽排期。

## ✨ 功能特点

- **🤖 AI 内容生成** - 支持 Claude、OpenAI 和 Gemini
- **🎯 Director 审核系统** - AI 质量控制，输出**逐条可执行的修改建议**（位置 + 原文 + 替换文本，不只是打分）
- **📅 时效性上下文** - 自动检测内容引用是否过时，保证生成内容使用当前的 AI 工具术语
- **📱 多平台发布** - Twitter/X、LinkedIn、Instagram、Pinterest、Threads、小红书
- **🎨 图片生成** - AI 自动生成配图（Gemini，带重试与退避）
- **📊 内容策略** - 定义内容支柱、主题，保持均衡的内容组合
- **🃏 卡片碰撞选题** - 把想法按「一卡一观点 + 标签」积累，碰撞跨标签卡片得到新鲜、不重复的选题；配套每周轮动的「故事提问」仪式持续注入真实第一方素材，对治内容自说自话、吃回音的漂移
- **🙋 人在环通知器** - 可选的 notify / await-reply 接口，让流水线能问人并按回复分支；没配置时自动降级到非交互路径
- **📰 日流内容管线** - 可选的每日流水线，与每周批量互补：监听内容源、给候选打分去重、请人挑一条、展开成多个差异化角度、生成贴合角度的帖子并排期；配超时闸口 + 零噪声 deadman，保证人在环节点不会卡死
- **📈 RLHF 学习** - 系统从你的反馈中持续改进
- **⏰ 智能排期** - 每个平台的最佳发布时间
- **🔄 守护进程模式** - 持续运行，自动生成和发布
- **🛡️ 生产级安全** - 限速、原子发布锁、崩溃恢复、12 小时滑动窗口 — 防止 daemon 重启后的群发事故

## 🤖 AI Agent 集成

PostAll 专为 AI Agent 自动化设计。使用我们的 **Agent CLI** 或通过 skill 文件集成。

### Agent CLI（新功能！）

专为 AI Agent 设计的命令行工具，所有输出都是 JSON 格式：

```bash
# 安装（从仓库安装——尚未发布到 PyPI）
pip install -e postall-agent

# 生成多平台内容
postall-agent generate --topic "AI 如何改变我们的工作方式" --platforms twitter,linkedin,xhs

# 输出示例（所有命令返回 JSON）
{
  "success": true,
  "draft_id": "abc123",
  "contents": {
    "twitter": {"thread": ["推文1...", "推文2...", "推文3..."]},
    "linkedin": {"post": "专业内容..."},
    "xhs": {"title": "小红书标题", "content": "笔记内容...", "tags": ["AI", "效率"]}
  },
  "image_prompt": "A futuristic workspace..."
}

# 生成配图
postall-agent image --draft abc123

# 发布到平台
postall-agent publish --draft abc123 --platforms twitter,linkedin

# 列出草稿
postall-agent list --status draft
```

完整文档请见 [postall-agent/README.md](postall-agent/README.md)。

### Skill 文件

用于 AI Agent 的 HTTP 发现方式：

| 文件 | URL | 说明 |
|------|-----|------|
| **SKILL.md** | [`https://postall.live/skill.md`](https://postall.live/skill.md) | AI Agent 完整集成指南 |
| **skill.json** | [`https://postall.live/skill.json`](https://postall.live/skill.json) | 机器可读的元数据 |

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Docker（可选，推荐）
- AI 服务商 API 密钥（Anthropic、OpenAI 或 Google）

### 安装

#### 方式一：Docker（推荐）

```bash
git clone https://github.com/qingxuantang/postall.git
cd postall

# 复制环境变量模板
cp .env.example .env
# 编辑 .env 填入你的 API 密钥

# 使用 Docker 启动
docker-compose up -d
```

#### 方式二：本地安装

```bash
git clone https://github.com/qingxuantang/postall.git
cd postall

# 安装依赖
pip install -e .

# 复制环境变量模板
cp .env.example .env
# 编辑 .env 填入你的 API 密钥

# 运行
python -m postall.cli daemon --project projects/example/project.yaml
```

### 基础配置

1. **设置 API 密钥**（`.env` 文件）：

```bash
ANTHROPIC_API_KEY=your_key_here
# 或
OPENAI_API_KEY=your_key_here
# 或
GEMINI_API_KEY=your_key_here
```

2. **配置你的品牌**（`projects/example/project.yaml`）：

```yaml
project_name: "我的品牌"
brand:
  name: "我的品牌"
  tagline: "品牌标语"
  voice:
    tone: "专业但友好"
    characteristics:
      - "清晰简洁"
      - "有帮助且有教育意义"
    avoid:
      - "激进的销售语言"
      - "技术术语"

platforms:
  twitter:
    enabled: true
  linkedin:
    enabled: true
```

3. **运行内容生成**：

```bash
# 生成内容
python -m postall.cli generate --project projects/example/project.yaml

# 或以守护进程运行（自动生成 + 发布）
python -m postall.cli daemon --project projects/example/project.yaml
```

## 📁 项目结构

```
postall/
├── postall/                    # 核心库
│   ├── cli.py                  # 命令行接口
│   ├── config.py               # 配置管理
│   ├── project_config.py       # 项目级配置加载
│   ├── length_guard.py         # 各平台字数上限
│   ├── cloud/                  # 核心服务
│   │   ├── daemon.py           # 后台守护进程
│   │   ├── generation_controller.py  # AI 内容生成
│   │   ├── telegram_bot.py     # Telegram 机器人
│   │   ├── notifier.py         # 旧版通知助手
│   │   ├── database.py         # 排期 / 发布数据库
│   │   ├── health.py           # 健康日报
│   │   └── media_server.py     # 配图公网托管
│   ├── director/               # AI 审核系统
│   │   └── director.py         # 质量控制
│   ├── executors/              # AI 模型执行器
│   │   ├── claude_api_executor.py
│   │   ├── claude_cli_executor.py
│   │   ├── gemini_api_executor.py
│   │   └── gemini_image_executor.py
│   ├── publishers/             # 平台发布器
│   │   ├── twitter_publisher.py
│   │   ├── linkedin_publisher.py
│   │   ├── instagram_publisher.py
│   │   ├── pinterest_publisher.py
│   │   ├── threads_publisher.py
│   │   ├── xhs_publisher.py        # 小红书
│   │   └── xhs_video_publisher.py  # 小红书视频
│   ├── cards/                  # 卡片碰撞选题 + 每周故事提问
│   ├── notify/                 # 可选的人在环通知器
│   ├── daily/                  # 可选的每日内容流管线（源 → 候选 → 角度 → 发布）
│   ├── generators/             # 内容生成器（如小红书卡片）
│   ├── learning/               # RLHF 系统
│   ├── rag/                    # 历史高分内容检索作 few-shot
│   ├── schedulers/             # 发布时间排期
│   ├── theory_framework/       # 内容框架（钩子、病毒评分）
│   └── utils/                  # 共享工具（时效性上下文等）
├── projects/
│   └── example/                # 示例项目（品牌和策略配置）
├── docs/                       # 落地页 + 设置指南
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

## 🔧 配置指南

### 品牌配置

在 `project.yaml` 中定义你的品牌身份：

```yaml
brand:
  name: "你的品牌"
  tagline: "品牌标语"
  website: "yourbrand.com"
  
  # 色彩方案（用于图片生成）
  colors:
    primary: "#3498DB"
    secondary: "#2ECC71"
    accent: "#E74C3C"
  
  # 语言风格指南
  voice:
    tone: "专业但友好"
    characteristics:
      - "清晰简洁"
      - "有帮助且有教育意义"
      - "真实可信"
    avoid:
      - "激进的销售语言"
      - "过度承诺或炒作"
      - "技术术语"
      - "陈词滥调"
```

### 内容策略

配置内容支柱和分布：

```yaml
content_strategy:
  # 内容支柱分布（总计需为100%）
  pillars:
    product_education: 35    # 产品教育
    industry_insights: 25    # 行业洞察
    tips_productivity: 20    # 技巧和方法
    customer_stories: 10     # 客户故事
    behind_scenes: 5         # 幕后花絮
    lead_magnet: 5           # 免费资源

  # 内容主题
  themes:
    - "入门指南"
    - "最佳实践"
    - "常见错误"
    - "成功案例"

  # 平台特定标签
  hashtags:
    twitter:
      - "#你的品牌"
      - "#你的行业"
    linkedin:
      - "#职场"
      - "#商业增长"
```

### 平台设置

配置每个平台：

```yaml
platforms:
  twitter:
    enabled: true
    language: "zh"    # 中文
    
  linkedin:
    enabled: true
    language: "en"    # 英文
    
  instagram:
    enabled: false    # 需要 Meta Business 设置
    
  pinterest:
    enabled: false
    
  threads:
    enabled: false
```

### 发布排期

设置最佳发布时间：

```yaml
timezone: "Asia/Shanghai"

generation_schedule:
  day: "saturday"     # 每周生成内容的日期
  time: "09:00"

posting_times:
  twitter: ["08:00", "12:00", "18:00"]
  linkedin: ["07:30", "12:00"]
  instagram: ["08:00", "17:00"]
```

## 📝 命令行命令

```bash
# 为所有平台生成内容
python -m postall.cli generate --project project.yaml

# 为特定平台生成内容
python -m postall.cli generate --project project.yaml --platform twitter

# 使用特定 AI 模型生成
python -m postall.cli generate --project project.yaml --model claude

# 发布待发内容
python -m postall.cli publish --project project.yaml

# 以守护进程运行（持续运行）
python -m postall.cli daemon --project project.yaml

# 审核生成的内容
python -m postall.cli review --project project.yaml

# 检查系统状态
python -m postall.cli status --project project.yaml
```

## 🤖 工作原理

### 内容生成流程

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│    品牌配置     │────▶│    AI 生成      │────▶│  Director 审核  │
│ (project.yaml)  │     │  (Claude/GPT)   │     │   (质量检查)    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                         │
                                                         ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│      发布       │◀────│    人工审核     │◀────│    内容就绪     │
│   (各平台)      │     │    (可选)       │     │    (已通过)     │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                         │
                                                         ▼
                                                ┌─────────────────┐
                                                │   RLHF 学习     │
                                                │    (改进)       │
                                                └─────────────────┘
```

### Director 审核系统

Director 是第二个 AI，用于审核生成的内容：

- **品牌一致性** - 是否符合你的语言风格和调性？
- **质量标准** - 是否写得好、有吸引力？
- **平台适配** - 是否针对目标平台进行了优化？
- **事实准确性** - 没有编造的统计数据或声明
- **编造证言检测** - 识别虚构的用户故事（具名人物 / 假对话引用）且无原始凭证（截图 / DM 图）时直接 REJECT
- **合规性** - 没有问题内容

#### 逐条可执行的修改反馈

每条扣分项，Director 会输出一个结构化的 `ReviewIssue`，包含：

- `dimension` —— 命中的评分维度
- `deduction` —— 扣了几分
- `location` —— 内容里的位置（例如"第2段"、"开头一句"）
- `original_text` —— 出问题的原文片段
- `suggestion` —— 具体的替换文本

示例：
```json
{
  "dimension": "factual_accuracy",
  "deduction": -0.3,
  "location": "第2段",
  "original_text": "全球AI数据中心耗电量排世界第四",
  "suggestion": "据BloombergNEF数据，全球AI数据中心耗电量已跻身全球第四"
}
```

这把审核从"打个分"变成"复制粘贴就改完"的编辑工作流。

### 时效性上下文

生成的内容会快速过时——"ChatGPT 4 刚发布" / "OpenAI 最新动态"这种引用很快就站不住。PostAll 的时效性模块：

- 维护一份"当前热门 AI 工具 / 当年趋势 / 已过时的引用"的清单
- 每次生成时，抓 Hacker News 首页，自动识别新工具
- 已知工具自动加入 `current_hot_tools`；未知工具标记给人确认
- 把这份最新清单注入生成 prompt，确保产出内容用的是当前的工具术语

### 生产级安全（守护进程模式）

发布守护进程内置了一组**真上服务器才能体感到价值**的安全机制：

- **限速** —— 每 `PUBLISH_RATE_WINDOW_HOURS` 时间窗内最多发 `PUBLISH_RATE_LIMIT` 篇（默认每 2 小时 3 篇）。daemon 重启后哪怕队列里有一堆 due 的帖子，也不会一次性全发出去（社交平台会判机器行为）
- **12 小时滑动窗口** —— 排程时间超过 12 小时前的帖子视为已弃用，永不自动发布；要重发必须手动重排
- **原子发布锁** —— 调用发布器前，`claim_post_for_publishing` 原子地把状态从 `scheduled → publishing`；并发循环或多个 daemon 实例不会发同一帖两次
- **崩溃恢复** —— 启动时把卡在 `publishing` 状态的行（来自 SIGKILL / OOM 中断）标为 `failed` 而不是 `scheduled`，防止下次重启误再发
- **预过滤未配置平台** —— 不消耗限速配额给你还没配置的平台

每条单独都有用；组合起来才能让 daemon 重启即使队列脏也不会出事。

### RLHF 学习

系统从你的反馈中学习：

1. **评价内容** - 将帖子标记为好、差或需要改进
2. **自定义反馈** - 提供具体的修改意见
3. **自动学习** - 系统根据模式调整未来的生成

## 📊 支持的平台

| 平台 | 发布 | 图片支持 | 备注 |
|------|------|----------|------|
| Twitter/X | ✅ | ✅ | 支持推文串 |
| LinkedIn | ✅ | ✅ | 个人和公司页面 |
| Instagram | ✅ | ✅ | 需要 Meta Business |
| Pinterest | ✅ | ✅ | Pin 创建 |
| Threads | ✅ | ✅ | Meta Threads API |
| 小红书 | ✅ | ✅ | 卡片生成 + 发布 |

## 🔐 环境变量

```bash
# AI 服务商（至少需要一个）
ANTHROPIC_API_KEY=       # Claude API
OPENAI_API_KEY=          # OpenAI API
GEMINI_API_KEY=          # Gemini API

# Twitter/X
TWITTER_ENABLED=true
TWITTER_API_KEY=
TWITTER_API_SECRET=
TWITTER_ACCESS_TOKEN=
TWITTER_ACCESS_SECRET=

# LinkedIn
LINKEDIN_ENABLED=true
LINKEDIN_ACCESS_TOKEN=
LINKEDIN_CLIENT_ID=
LINKEDIN_CLIENT_SECRET=
LINKEDIN_PERSON_URN=

# Instagram (Meta)
INSTAGRAM_ENABLED=false
INSTAGRAM_ACCESS_TOKEN=
INSTAGRAM_BUSINESS_ACCOUNT_ID=

# Pinterest
PINTEREST_ENABLED=false
PINTEREST_ACCESS_TOKEN=

# Telegram 机器人（可选，用于通知）
TELEGRAM_BOT_ENABLED=false
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

## 🛠 开发

```bash
# 克隆仓库
git clone https://github.com/qingxuantang/postall.git
cd postall

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows 使用 `venv\Scripts\activate`

# 以开发模式安装
pip install -e ".[dev]"

# 运行测试
pytest

# 格式化代码
black postall/
```

## 🤝 贡献

欢迎贡献！请随时提交 Pull Request。

1. Fork 仓库
2. 创建你的功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交你的更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📖 文档

- **[平台 API 设置指南](docs/PLATFORM_SETUP_CN.md)** - 如何获取各平台 API 凭证
- **[Platform API Setup Guide](docs/PLATFORM_SETUP.md)** - How to get API credentials (English)

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🙏 致谢

基于以下技术构建：
- [Anthropic Claude](https://anthropic.com) - 主要 AI 引擎
- [Google Gemini](https://ai.google.dev) - 图片生成
- [OpenAI](https://openai.com) - 备选 AI 服务商

---

**网站：** [postall.live](https://postall.live)

**有问题？** 欢迎提 Issue 或发起讨论！
