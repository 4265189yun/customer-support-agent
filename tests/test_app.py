import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.agent import run
from app.main import app, request_times
from app.session import chat


class AgentTest(unittest.TestCase):
    def test_routes_to_logistics_tool(self):
        result = run("订单 A123 的快递现在到哪里了")
        self.assertEqual(result["route"], "logistics_tool")
        self.assertEqual(result["steps"][0]["tool"], "query_logistics")

    def test_routes_policy_to_rag(self):
        result = run(
            "已发货订单能取消吗",
            rag_fn=lambda _: {"answer": "不能直接取消。", "sources": [], "total_tokens": 0},
        )
        self.assertEqual(result["route"], "rag")

    def test_distinguishes_policy_from_realtime_logistics(self):
        fake_rag = lambda _: {"answer": "policy", "sources": [], "total_tokens": 0}
        self.assertEqual(run("如何查询物流进度", rag_fn=fake_rag)["route"], "rag")
        self.assertEqual(run("帮我查一下包裹位置", rag_fn=fake_rag)["route"], "logistics_tool")
        self.assertEqual(run("A123 现在是什么状态", rag_fn=fake_rag)["route"], "logistics_tool")

    def test_session_resumes_pending_tool_call(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.db"
            first = chat("demo", "我的快递到哪里了", path=path)
            second = chat("demo", "A123", path=path)
        self.assertEqual(first["pending_action"], "query_logistics")
        self.assertTrue(second["resumed"])
        self.assertEqual(second["steps"][0]["result"]["order_id"], "A123")

    def test_session_keeps_waiting_without_order_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.db"
            chat("demo", "我的快递到哪里了", path=path)
            second = chat("demo", "我没有订单号", path=path)
        self.assertEqual(second["route"], "logistics_tool")
        self.assertEqual(second["pending_action"], "query_logistics")

    def test_api_key_and_rate_limit(self):
        request_times.clear()
        client = TestClient(app)
        payload = {"session_id": "demo", "message": "我的快递到哪里了"}
        with patch.dict(
            os.environ,
            {"ASSISTANT_API_KEY": "test-key", "ASSISTANT_RATE_LIMIT": "1"},
        ):
            self.assertEqual(client.post("/assistant/chat", json=payload).status_code, 401)
            headers = {"X-API-Key": "test-key"}
            self.assertEqual(
                client.post("/assistant/chat", json=payload, headers=headers).status_code,
                200,
            )
            self.assertEqual(
                client.post("/assistant/chat", json=payload, headers=headers).status_code,
                429,
            )


if __name__ == "__main__":
    unittest.main()
