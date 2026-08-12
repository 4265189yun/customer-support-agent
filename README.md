# 企业订单智能客服 Agent

面向企业订单客服场景的 AI Agent：政策问题走 RAG，实时物流问题调用业务工具，并支持跨请求会话恢复、API 鉴权和限流。

## 能力

- Qdrant + FastEmbed 语义检索，回答附带知识来源；
- 物流工具返回确定性业务数据，避免模型编造订单状态；
- SQLite 保存待处理任务，用户下一轮补充订单号后自动恢复；
- FastAPI + Pydantic 提供请求校验、API Key 和滑动窗口限流；
- 模型请求支持超时与临时错误重试；
- 自动测试覆盖路由、工具、会话、鉴权和限流；
- 32 条固定评估样本量化路由、参数提取、会话恢复和检索质量。

## 架构

```mermaid
flowchart LR
    U[用户] --> API[FastAPI]
    API --> SEC[鉴权与限流]
    SEC --> S[SQLite 会话]
    S --> R{任务路由}
    R -->|政策问题| KB[Qdrant RAG]
    KB --> LLM[Kimi]
    R -->|实时物流| T[物流工具]
```

## 运行

Docker：

```powershell
$env:ASSISTANT_API_KEY='demo-secret'
$env:LLM_API_KEY='你的 Kimi API Key'
docker compose up --build
```

打开 `http://127.0.0.1:8000/docs`，授权后调用 `POST /assistant/chat`：

```json
{"session_id":"demo-1","message":"我的快递现在到哪里了"}
```

系统会要求订单号。使用同一个 `session_id` 再发送 `A123`，响应将包含 `resumed: true` 和 `query_logistics` 执行轨迹。

## 测试

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Linux/macOS 将 `.\.venv\Scripts\` 替换为 `./.venv/bin/`。测试无需模型密钥。

## 自动评估

```powershell
.\.venv\Scripts\python.exe .\evaluate.py
```

当前固定评估集包含 32 条样本：

| 指标 | 基线 | 当前 |
|---|---:|---:|
| 路由准确率 | 66.7% | 100% |
| 订单号提取准确率 | 100% | 100% |
| 会话恢复准确率 | 50% | 100% |
| 检索 Top-1 准确率 | 100% | 100% |
| 总体准确率 | 81.2% | 100% |

基线暴露了“政策查询误走实时工具”和“缺少订单号时清除待办”等问题，修复位于共享路由与会话层。该结果仅代表仓库内的小型固定评估集，不等同于生产准确率。

## 配置

| 环境变量 | 用途 | 默认值 |
|---|---|---|
| `ASSISTANT_API_KEY` | 客户端访问密钥 | 必填 |
| `ASSISTANT_RATE_LIMIT` | 单个密钥每分钟请求数 | `10` |
| `LLM_API_KEY` | 模型服务密钥 | 必填 |
| `LLM_API_URL` | OpenAI 兼容接口地址 | Kimi Chat Completions |
| `LLM_MODEL` | 模型名称 | `kimi-k2.6` |

## 目录

```text
app/
  main.py      # FastAPI、鉴权、限流
  session.py   # SQLite 会话状态
  agent.py     # RAG / 工具路由
  rag.py       # Qdrant 检索与回答生成
  llm.py       # 模型调用与重试
tests/
evals/
knowledge/
```

## 项目边界

- 物流数据为演示数据，生产环境应替换为带权限校验的业务 API；
- SQLite 和进程内限流适合单实例，多实例应使用共享数据库、Redis 或 API 网关；
- 示例知识库为虚构政策，用于展示 Agent 工程链路。
