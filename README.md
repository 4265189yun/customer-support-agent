# 订单售后 AI 助手

一个已经接入真实积分商城、部署生产环境并提交微信小程序审核的 AI 应用案例。

它不是让大模型直接“查数据库、做退款”，而是把能力拆成两层：模型负责理解用户意图，业务系统负责身份校验、订单选择、规则判断和确定性回答。

## 线上 V1 能力

- 查询当前用户的订单状态；
- 查询售后申请进度；
- 对具体订单做售后资格预检；
- 查询退换货时效、凭证等通用规则；
- 用户未明确订单时返回 `ORDER_REQUIRED`，禁止猜测最近订单；
- 模型超时或不可用时自动降级到确定性意图规则；
- 只读 AI 边界：不自动退款、不取消订单、不审核售后。

## 真实项目架构

```mermaid
flowchart LR
    U[微信小程序用户] --> UI[订单售后助手]
    UI --> API[Spring Boot API]
    API --> AUTH[Sa-Token 登录态]
    AUTH --> INTENT[意图识别]
    INTENT -->|模型可用| KIMI[Kimi]
    INTENT -->|模型失败| FALLBACK[确定性降级]
    INTENT --> ORDER[订单与售后服务]
    ORDER --> ACL[用户归属校验]
    ACL --> DB[(MySQL)]
    ORDER --> RULES[现有售后规则]
```

生产技术栈：Java 17、Spring Boot、MyBatis-Plus、MySQL、Sa-Token、Kimi、Vue 3 / uni-app、微信小程序。

## 核心设计

### 1. AI 不拥有业务权限

模型输出仅包含结构化意图和用户原文中明确出现的订单号。后端重新校验登录用户、订单归属和业务状态，模型结果不能直接触发资金或订单状态写入。

### 2. 不猜订单

用户说“包裹现在走到哪里了”但没有指定订单时，后端返回：

```json
{
  "state": "ORDER_REQUIRED",
  "intent": "ORDER_STATUS",
  "orderId": null
}
```

小程序展示最近订单供用户明确选择，选择后静默续接原问题，不重复发送用户消息。

### 3. 通用规则与订单资格分离

- “退换货需要什么条件”读取通用售后配置；
- “这个订单能退吗”才读取当前订单并做资格预检；
- 最终时限、数量、凭证和积分回退继续复用原售后提交校验，不复制金融规则。

### 4. 失败可降级

模型服务不可用时，规则分类器继续覆盖订单状态、售后进度、售后资格与售后规则。验收曾发现“包裹”未进入降级词表，测试复现后在共享分类入口修复。

## 安全边界

- 用户身份只从服务端登录态读取，不信任请求中的 `userId`；
- 订单 ID、订单号和售后 ID 查询均限定当前用户；
- 订单详情、列表、支付、取消、确认收货、退款和售后接口统一做登录与归属校验；
- API Key、数据库密码、微信密钥和证书仅存在服务器环境变量中；
- 生产测试登录入口已移除；
- 仓库不包含生产数据、访问令牌、私钥或证书。

## 验收结果

- 后端全量测试：63 项，0 失败，5 项原有跳过；
- 覆盖 6 种订单状态和 7 种售后状态；
- 覆盖模型失败降级、订单归属隔离和未选订单不猜测；
- 小程序 TypeScript 类型检查与微信构建通过；
- 生产服务部署后健康，未登录访问订单、售后和助手接口均返回 401；
- V1 已提交微信小程序平台审核。

详细复盘见 [生产案例说明](docs/production-case-study.md) 与 [接口和安全契约](docs/api-and-security.md)。真实业务代码变更见 [points-mall PR #2](https://github.com/4265189yun/points-mall/pull/2)。

## 可运行的脱敏参考实现

本仓库的 `app/` 提供一个独立 FastAPI 参考实现，用虚构订单与政策演示同类 Agent 工程能力：

- RAG 政策检索；
- 确定性工具调用；
- 缺少订单号时保存待处理任务；
- API Key、限流、会话恢复；
- 自动测试与 32 条固定评估集。

它不连接生产数据库，生产系统以 `points-mall` 中的 Java 实现为准。

### 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
$env:ASSISTANT_API_KEY='local-demo-key'
$env:LLM_API_KEY='你的模型 API Key'
docker compose up --build
```

打开 `http://127.0.0.1:8000/docs`，调用 `POST /assistant/chat`。

### 测试与评估

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe .\evaluate.py
```

固定评估集当前为 32/32。该结果只代表仓库内的脱敏样本，不等同于生产准确率。

## 目录

```text
app/                         # 可运行的脱敏 FastAPI 参考实现
tests/                       # 鉴权、路由、工具与会话测试
evals/                       # 固定评估集
knowledge/                   # 虚构政策知识库
docs/production-case-study.md
docs/api-and-security.md
```

## 项目定位

这是一个“AI + 真实业务系统”的工程案例，重点不在聊天 UI，而在可控性：模型负责理解，业务系统负责事实、权限和执行。
