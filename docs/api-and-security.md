# 接口和安全契约

## 对话请求

```json
{
  "message": "这个订单能退吗",
  "orderId": 12345
}
```

`orderId` 由用户在小程序订单列表中明确选择。即使提供该字段，后端仍以当前登录用户限定查询。

## 对话响应

```json
{
  "intent": "AFTER_SALE_ELIGIBILITY",
  "state": "ANSWERED",
  "source": "MODEL",
  "orderId": 12345,
  "answer": "当前订单状态支持进入售后申请。最终资格将在提交时实时校验。",
  "actionLabel": "申请售后",
  "actionUrl": "/pages/user/after-sale-apply?orderId=12345"
}
```

`source` 用于服务观测，不在普通用户界面展示。

## 订单缺失状态

```json
{
  "intent": "ORDER_STATUS",
  "state": "ORDER_REQUIRED",
  "source": "FALLBACK",
  "orderId": null,
  "answer": "请先选择要咨询的订单，我不会替你猜测订单。"
}
```

## 意图集合

- `ORDER_STATUS`
- `AFTER_SALE_STATUS`
- `AFTER_SALE_ELIGIBILITY`
- `AFTER_SALE_POLICY`
- `UNKNOWN`

## 信任边界

| 输入 | 是否信任 | 处理方式 |
|---|---|---|
| 登录用户 ID | 是 | 服务端从 Sa-Token 获取 |
| 请求中的 `userId` | 否 | 忽略或覆盖 |
| 请求中的 `orderId` | 否 | 使用当前用户再次查询 |
| 模型意图 | 部分 | 只决定只读路由 |
| 模型提取的订单号 | 否 | 强制附加当前用户条件 |
| 售后金额、积分与资格 | 否 | 复用现有业务服务实时校验 |

## 敏感配置

生产配置只使用环境变量：

- `ASSISTANT_LLM_API_KEY`
- `ASSISTANT_LLM_API_URL`
- `ASSISTANT_LLM_MODEL`
- 数据库、Redis、微信支付和证书相关变量

仓库只保留变量名和安全默认值，不保存真实值。
