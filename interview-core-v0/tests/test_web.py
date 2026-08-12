import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ai_ux_core.application import build_demo_application
from ai_ux_core.web import build_server


ROOT = Path(__file__).parents[1]


class InterviewWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        application = build_demo_application(ROOT)
        cls.server = build_server(
            host="127.0.0.1",
            port=0,
            application=application,
            static_dir=ROOT / "static",
        )
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request_json(
        self,
        path: str,
        *,
        method: str = "GET",
        payload: dict | None = None,
    ) -> tuple[int, dict]:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=2) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def create_session(self) -> dict:
        status, session = self.request_json(
            "/api/sessions",
            method="POST",
            payload={},
        )
        self.assertEqual(status, 201)
        return session

    def test_health_and_static_participant_page(self) -> None:
        status, health = self.request_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")

        with urlopen(f"{self.base_url}/", timeout=2) as response:
            html = response.read().decode("utf-8")
        self.assertIn("产品体验访谈", html)

    def test_create_session_and_knowledge_enhanced_answer(self) -> None:
        session = self.create_session()
        self.assertEqual(session["status"], "active")
        self.assertEqual(session["current_guide_order"], 1)

        status, result = self.request_json(
            f"/api/sessions/{session['id']}/answers",
            method="POST",
            payload={
                "final_transcript": "后面的菜经常冻住，但是门边饮料不够冷。",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["decision"]["question_source"], "knowledge")
        self.assertIn(
            "fridge_airflow_001",
            result["decision"]["retrieved_card_ids"],
        )
        self.assertEqual(result["session"]["turn_count"], 1)

    def test_complete_interview_through_api(self) -> None:
        session = self.create_session()
        answers = [
            "后面的菜经常冻住，但是门边饮料不够冷。",
            "通常就在后壁附近，塞满东西的时候更明显。",
            "蔬菜保存时间变短了，只能换一个位置。",
        ]
        result = None
        for answer in answers:
            status, result = self.request_json(
                f"/api/sessions/{session['id']}/answers",
                method="POST",
                payload={"final_transcript": answer},
            )
            self.assertEqual(status, 200)

        assert result is not None
        self.assertEqual(result["decision"]["action"], "end")
        self.assertEqual(result["session"]["status"], "completed")
        self.assertEqual(result["session"]["turn_count"], 3)

    def test_invalid_answer_does_not_mutate_session(self) -> None:
        session = self.create_session()
        status, payload = self.request_json(
            f"/api/sessions/{session['id']}/answers",
            method="POST",
            payload={"final_transcript": "   "},
        )
        self.assertEqual(status, 400)
        self.assertIn("empty", payload["error"].lower())

        status, unchanged = self.request_json(f"/api/sessions/{session['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(unchanged["turn_count"], 0)

    def test_unknown_session_returns_404(self) -> None:
        status, payload = self.request_json("/api/sessions/session_missing")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "session_not_found")


if __name__ == "__main__":
    unittest.main()
