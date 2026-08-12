import re

from app.rag import answer


# 演示数据；生产环境应替换为带权限校验的物流 API。
SHIPMENTS = {
    "A123": {
        "status": "运输中",
        "location": "杭州市余杭转运中心",
        "updated_at": "2026-08-12 10:30",
    }
}


def extract_order_id(text):
    match = re.search(r"(?<![A-Za-z0-9])[A-Za-z]\d{3,}(?![A-Za-z0-9])", text)
    return match.group(0).upper() if match else None


def query_logistics(order_id):
    order_id = order_id.strip().upper()
    shipment = SHIPMENTS.get(order_id)
    return {"found": bool(shipment), "order_id": order_id, **(shipment or {})}


def is_realtime_logistics(text):
    if any(word in text for word in ("如何", "怎么", "规则", "多久")):
        return False
    realtime_intent = any(
        word in text for word in ("我的", "现在", "到哪", "在哪", "位置", "查一下", "状态")
    )
    return realtime_intent and (
        extract_order_id(text) is not None
        or any(word in text for word in ("物流", "快递", "运输", "包裹"))
    )


def run(question, rag_fn=answer, logistics_fn=query_logistics):
    if not is_realtime_logistics(question):
        result = rag_fn(question)
        return {"route": "rag", **result}

    order_id = extract_order_id(question)
    if not order_id:
        return {
            "route": "logistics_tool",
            "answer": "请提供订单号，我才能查询实时物流位置。",
            "steps": [],
        }

    result = logistics_fn(order_id)
    answer_text = (
        f"订单 {order_id} 当前状态为{result['status']}，最新位置是{result['location']}，"
        f"更新时间为{result['updated_at']}。"
        if result["found"]
        else f"没有查到订单 {order_id} 的物流信息。"
    )
    return {
        "route": "logistics_tool",
        "answer": answer_text,
        "steps": [
            {"tool": "query_logistics", "arguments": {"order_id": order_id}, "result": result}
        ],
    }
