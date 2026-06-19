# 项目计划 v2：基于大语言模型任务规划的信息追踪卡片系统

## 0. 项目定位

项目名称暂定：

**基于大语言模型任务规划的信息追踪卡片系统**

英文名：

**LLM-based Task Planning for Personal Tracking Dashboards**

本项目不是单纯的爬虫系统，也不是普通的数据可视化 Dashboard。项目核心是：

> 使用大语言模型将用户模糊的自然语言追踪需求，可靠地转换为后端可执行的信息追踪任务，并生成可视化追踪卡片。

用户可以输入类似：

```text
帮我跟踪夏尔的信息
```

```text
记录新加坡飞东京 7 月 15 日的机票价格
```

```text
每周总结 OpenAI 的重要新闻
```

系统需要通过 LLM 完成任务理解、可用数据源检索、追踪方案推荐、结构化 JSON 生成、缺失字段追问和结果解释。后端负责校验 LLM 输出，保证任务配置可执行，避免模型编造不存在的数据源或指标。

---

## 1. 核心目标

本项目重点实现一个 **LLM Task Planner**，它负责把用户自然语言变成可执行的追踪任务。

核心流程：

```text
用户自然语言输入
↓
Embedding / 规则检索相关 connector 文档
↓
LLM 根据用户需求 + connector 上下文 + JSON schema 生成任务方案
↓
后端使用 Pydantic 校验 JSON
↓
如果信息不足，生成 clarification questions
↓
如果 JSON 不合法，进入 repair prompt 修复流程
↓
用户确认后创建 Tracking Card
↓
Connector 获取或模拟数据
↓
LLM 根据卡片数据生成趋势解释
```

项目重点不是“随便爬网页”，而是：

```text
LLM 规划任务
后端校验任务
Connector 执行任务
前端展示任务
LLM 解释数据
```

---

## 2. 课程要求适配点

本项目应明确体现以下大模型课程知识点：

```text
1. Prompt engineering：设计任务规划 prompt，要求模型输出严格 JSON。
2. Instruction following：用户自然语言指令被转换为可执行配置。
3. Context injection：将 connector registry / connector docs 作为上下文输入模型。
4. Embedding / Retrieval：根据用户需求检索最相关的 connector 文档。
5. Structured output：LLM 输出可校验的 tracking task JSON。
6. Hallucination control：限制模型只能选择已注册 connector 和 allowed metrics。
7. Schema validation：用 Pydantic 校验模型输出是否可执行。
8. Repair / Clarification workflow：模型输出错误或信息不足时自动修复或追问。
9. Evaluation：测试多条用户输入，统计 JSON 合法率、connector 命中率、字段完整率。
```

报告和答辩中不要把项目描述为“调用 ChatGPT API 的网页”，而要描述为：

> 一个围绕 LLM 输出控制、任务规划、检索增强上下文和后端可执行性校验设计的大模型应用系统。

---

## 3. 系统整体架构

建议目录结构：

```text
tracking-dashboard/
│
├── backend/
│   ├── main.py
│   ├── schemas.py
│   ├── llm_parser.py
│   ├── llm_prompts.py
│   ├── connector_registry.json
│   ├── connector_retriever.py
│   ├── task_validator.py
│   ├── repair_handler.py
│   ├── mock_connectors.py
│   ├── database.py
│   └── requirements.txt / pyproject.toml
│
├── frontend/
│   ├── package.json
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api.js
│       ├── components/
│       │   ├── InputBox.jsx
│       │   ├── ProposalPanel.jsx
│       │   ├── TrackingCard.jsx
│       │   ├── Dashboard.jsx
│       │   └── ClarificationPanel.jsx
│       └── styles.css
│
└── README.md
```

技术路线：

```text
前端：React + Vite
后端：FastAPI
数据库：SQLite
图表：ECharts / Recharts
LLM：OpenAI API 或其他大模型 API
Embedding：OpenAI embedding API / 本地轻量 embedding / 先用关键词检索过渡
定时任务：第一版先手动刷新，后续可加 APScheduler
```

---

## 4. LLM Task Planner 功能

### 4.1 自然语言输入

用户输入一句自然语言，系统不要求用户一开始填写完整表单。

示例：

```text
帮我跟踪夏尔的信息
```

```text
帮我记录新加坡飞东京 7 月 15 日的机票价格，低于 2200 提醒我
```

```text
帮我每周总结 OpenAI 的新闻
```

系统需要识别：

```text
domain：领域，例如 f1 / flight_price / news / custom_web
entity：追踪对象，例如 Charles Leclerc / SIN-TYO / OpenAI
intent：用户意图，例如 track_driver / track_flight_price / summarize_news
missing_fields：缺失字段
candidate_metrics：候选追踪指标
```

---

### 4.2 Connector Registry

系统必须维护一个 connector registry，记录当前系统真正支持的数据源和指标。

示例 `connector_registry.json`：

```json
{
  "connectors": [
    {
      "name": "f1_connector",
      "domain": "f1",
      "description": "Track Formula 1 driver performance, race results, qualifying results, points and fastest laps.",
      "required_fields": ["driver", "season"],
      "allowed_metrics": [
        "race_position",
        "qualifying_position",
        "points",
        "fastest_lap",
        "teammate_comparison",
        "recent_trend"
      ],
      "unsupported": ["private_team_radio", "driver_emotion", "unverified_rumors"]
    },
    {
      "name": "flight_price_connector",
      "domain": "flight_price",
      "description": "Track flight price changes for a specified route and departure date.",
      "required_fields": ["origin", "destination", "departure_date"],
      "allowed_metrics": [
        "lowest_price",
        "price_history",
        "price_change",
        "budget_line",
        "buying_advice"
      ],
      "unsupported": ["guaranteed_lowest_future_price", "all_airlines_global_history"]
    },
    {
      "name": "news_connector",
      "domain": "news",
      "description": "Track keyword-based news and generate periodic summaries.",
      "required_fields": ["keywords"],
      "allowed_metrics": [
        "latest_articles",
        "weekly_summary",
        "source_count",
        "important_updates"
      ],
      "unsupported": ["private_social_media", "paywalled_content"]
    }
  ]
}
```

LLM 只能选择 registry 中存在的 connector 和 allowed metrics。后端必须校验这一点。

---

### 4.3 Connector Retrieval

不要每次把全部 connector 文档都塞进 prompt。推荐流程：

```text
用户 query
↓
对 query 做 embedding 或关键词匹配
↓
检索最相关的 connector 文档
↓
将检索结果作为上下文注入 prompt
```

第一版可以先用关键词规则实现：

```text
出现 F1 / 夏尔 / 勒克莱尔 / Leclerc → 检索 f1_connector
出现 机票 / 航班 / flight / ticket → 检索 flight_price_connector
出现 新闻 / news / 总结 → 检索 news_connector
```

后续再替换为 embedding 检索。

---

### 4.4 LLM 输出结构化 JSON

LLM 需要输出结构化 tracking task proposal，而不是随意自然语言。

推荐输出格式：

```json
{
  "domain": "f1",
  "entity": "Charles Leclerc",
  "intent": "track_driver_information",
  "needs_clarification": false,
  "clarification_questions": [],
  "proposals": [
    {
      "card_type": "f1_season_performance",
      "title": "Charles Leclerc 赛季表现卡",
      "description": "追踪正赛排名、积分变化和近期表现趋势。",
      "connector": "f1_connector",
      "source_type": "verified_connector",
      "metrics": ["race_position", "points", "recent_trend"],
      "required_fields": {
        "driver": "Charles Leclerc",
        "season": "2026"
      },
      "visualization": {
        "chart_type": "line",
        "x_axis": "race",
        "y_axis": "points"
      }
    }
  ]
}
```

如果信息不足，例如用户只说“帮我追踪机票”，则返回：

```json
{
  "domain": "flight_price",
  "entity": null,
  "intent": "track_flight_price",
  "needs_clarification": true,
  "clarification_questions": [
    "你想追踪哪条航线？请提供出发地和目的地。",
    "你的出发日期是什么？",
    "是否需要设置预算提醒？"
  ],
  "proposals": []
}
```

---

## 5. Validation 和 Repair 机制

### 5.1 Task Validator

后端必须校验 LLM 输出，不允许直接相信模型。

检查内容：

```text
1. connector 是否存在于 connector_registry
2. metrics 是否都属于 allowed_metrics
3. required_fields 是否完整
4. source_type 是否合法
5. visualization 是否可被前端支持
6. JSON 是否符合 Pydantic schema
```

如果校验通过，才允许进入用户确认和卡片创建流程。

---

### 5.2 Repair Prompt

如果 LLM 输出非法配置，不直接失败，而是进入修复流程。

示例：

```text
The previous JSON is invalid:
- connector "random_f1_site" is not supported.
- metric "driver_mood" is not allowed by f1_connector.

Please regenerate a valid JSON using only the available connectors and allowed metrics.
```

修复后再次校验。

最多尝试 1-2 次，仍失败则向用户说明原因。

---

### 5.3 Clarification Questions

如果用户信息不足，不应强行创建任务。

示例：

```text
用户：帮我追踪机票
系统：你想追踪哪条航线？你的出发日期是什么？是否需要预算提醒？
```

用户补充后，再重新进入 task planning 流程。

---

## 6. Tracking Card 功能

用户确认某个 proposal 后，系统创建 Tracking Card。

卡片包含：

```text
card_id
title
card_type
source_type
connector
source_config
metrics
latest_data
history_data
visualization
ai_summary
created_at
updated_at
```

示例 F1 卡片：

```text
Charles Leclerc 赛季表现卡
- 最新排名：P2
- 当前积分：63
- 最近五站：P5 / P3 / P4 / P6 / P2
- 图表：正赛排名折线图、积分变化图
- AI 总结：最近五站成绩整体稳定，积分持续增长，最近一站取得 P2。
```

示例机票卡片：

```text
SIN → TYO 机票价格追踪卡
- 当前最低价：2380 CNY
- 过去五天价格：2580 / 2520 / 2490 / 2420 / 2380
- 图表：价格折线图、预算线
- AI 总结：最近五天价格持续下降，当前低于近期均值，可以继续观察。
```

第一版可以使用 mock data，后续替换为真实 connector。

---

## 7. AI Summary 功能

每张卡片都要有 AI summary。

LLM 输入：

```text
卡片类型
追踪指标
最近数据
历史数据
用户偏好或提醒条件
```

LLM 输出简短解释：

```text
最近五站成绩整体稳定，积分持续增长，最近一站取得 P2，表现有明显上升趋势。
```

或：

```text
最近五天机票价格从 2580 元下降到 2380 元，当前低于近期均值。若行程固定，可以继续观察 2-3 天并设置低价提醒。
```

注意：AI summary 必须基于已有数据，不允许编造未提供的事实。

---

## 8. 实验性网页提取功能

这是加分功能，不是主功能。

当用户需求不属于已验证 connector 时，可以提示使用实验性网页提取。

流程：

```text
用户提供 URL + 想提取的信息
↓
系统提示风险
↓
用户确认
↓
后端读取公开 HTML
↓
检测 table / list / structured text
↓
LLM 生成 extraction schema
↓
后端固定 extractor 执行提取
↓
成功则创建 experimental card
失败则说明原因
```

必须遵守：

```text
1. 不让 LLM 生成并执行任意 Python 代码
2. 用户必须主动提供 URL 或明确确认
3. 只处理公开网页
4. 实验卡片必须标注 Experimental Source
5. 失败时说明原因，例如动态加载、需要登录、无结构化表格
```

LLM 允许输出 extraction schema：

```json
{
  "mode": "html_table",
  "target_entity": "Charles Leclerc",
  "fields": ["position", "points"]
}
```

但不允许输出并执行爬虫代码。

---

## 9. 数据库存储

建议 SQLite 表：

### tasks

```text
task_id
user_query
domain
intent
connector
source_config_json
schedule
status
created_at
updated_at
```

### cards

```text
card_id
task_id
title
card_type
source_type
display_config_json
created_at
updated_at
```

### observations

```text
observation_id
card_id
timestamp
metric_name
metric_value
raw_data_json
```

### insights

```text
insight_id
card_id
summary_text
created_at
```

### validation_logs

```text
log_id
user_query
llm_output_json
is_valid
error_messages
repair_attempted
created_at
```

### alerts

```text
alert_id
card_id
condition_json
status
created_at
```

---

## 10. 后端接口设计

### GET `/api/health`

检查后端是否运行。

---

### POST `/api/parse-task`

输入用户自然语言，返回 LLM 解析结果和推荐 proposal。

输入：

```json
{
  "user_query": "帮我跟踪夏尔的信息"
}
```

输出：

```json
{
  "domain": "f1",
  "entity": "Charles Leclerc",
  "intent": "track_driver_information",
  "needs_clarification": false,
  "clarification_questions": [],
  "proposals": []
}
```

---

### POST `/api/validate-task`

校验 LLM 输出的 proposal 是否可执行。

---

### POST `/api/cards`

用户确认后创建卡片。

---

### GET `/api/cards`

获取已有卡片列表。

---

### POST `/api/cards/{card_id}/refresh`

刷新某张卡片数据。

---

### POST `/api/cards/{card_id}/summarize`

根据当前卡片数据生成 AI summary。

---

### POST `/api/experimental/extract-preview`

实验性网页提取预览。

---

## 11. 前端页面设计

### Dashboard 首页

功能：

```text
自然语言输入框
快捷入口按钮
已有卡片列表
最近更新状态
```

---

### ProposalPanel

显示 LLM 解析结果：

```text
我理解你想追踪：F1 车手 Charles Leclerc
推荐卡片：赛季表现卡 / 新闻动态卡
需要补充：season / metrics 等
```

提供按钮：

```text
创建推荐卡片
自定义指标
重新生成
```

---

### ClarificationPanel

当 `needs_clarification = true` 时显示追问问题，用户补充后重新提交。

---

### TrackingCard

显示：

```text
标题
最新数据
小图表
AI summary
数据源状态
更新时间
```

---

### Card Detail Page

显示完整数据：

```text
完整折线图
数据表
原始记录
AI 分析
提醒规则
编辑配置
删除/暂停
```

---

## 12. MVP 范围

### 第一阶段已完成/正在完成

```text
1. FastAPI 后端初始化
2. /api/health
3. /api/parse-task mock 版本
4. /api/cards 内存创建卡片
5. /api/cards 查询卡片
6. mock F1 / 机票 / 新闻数据
```

### MVP 必做

```text
1. React 前端基础页面
2. 输入自然语言后调用 /api/parse-task
3. 显示 proposal
4. 用户点击 proposal 创建 card
5. Dashboard 展示卡片
6. SQLite 保存 cards / tasks / observations
7. connector_registry.json
8. task_validator.py 校验 connector 和 metrics
9. LLM prompt 文件，后续替换 mock parser
10. AI summary 生成，先 mock，后接 LLM API
```

### 强烈建议做

```text
1. connector 文档检索：先关键词，后 embedding
2. repair prompt 机制
3. clarification questions 流程
4. validation_logs 表
5. 小型 evaluation set
```

### 加分功能

```text
1. 实验性网页提取
2. 自然语言修改卡片配置
3. 提醒规则
4. CSV 手动导入
5. 简单定时刷新
```


---

## 13. Evaluation 设计

为了体现大模型系统评价，需要准备一个小测试集，例如 20 条用户输入。

测试指标：

```text
1. JSON 合法率：LLM 输出是否能被 Pydantic 解析
2. Connector 命中率：是否选择正确 connector
3. Metrics 合法率：是否只使用 allowed_metrics
4. 字段完整率：required_fields 是否完整
5. 追问合理性：信息不足时是否提出正确问题
6. 幻觉率/不可执行率：是否编造不存在的数据源或指标
7. Repair 成功率：非法输出经过 repair 后是否能变合法
```

测试样例：

```text
帮我跟踪夏尔的信息
帮我记录新加坡飞东京 7 月 15 日机票价格
帮我追踪机票
每周总结 OpenAI 新闻
帮我看维斯塔潘和夏尔谁最近表现更好
低于 2000 元提醒我买票
追踪这个网页里夏尔的积分和排名
```

最终报告中展示一张 evaluation table。

---

## 14. 开发优先级

当前最重要的开发顺序：

```text
1. 保持现有 FastAPI mock 接口可运行
2. 建 React 前端，把 parse-task → proposal → create-card → dashboard 跑通
3. 加 SQLite，让卡片重启后不丢失
4. 加 connector_registry.json
5. 加 task_validator.py
6. 把 mock parser 替换为 LLM parser
7. 加 prompt + schema + validation + repair
8. 加 AI summary
9. 加 evaluation set
10. 再考虑实验性网页提取
```

不要一开始就卡在真实 API、爬虫和机票数据源上。先把 LLM 任务规划闭环做出来。

---

## 15. 项目一句话总结

> 本项目构建一个基于大语言模型任务规划的信息追踪卡片系统。用户通过自然语言表达想关注的信息，系统使用 connector 检索、上下文注入、结构化 JSON 输出和后端校验，将模糊需求转换为可执行的数据追踪任务，并自动生成可视化卡片和 AI 趋势解释。

更短版本：

> 用 LLM 把“我想关注什么”变成“系统可以执行的数据追踪任务”。
