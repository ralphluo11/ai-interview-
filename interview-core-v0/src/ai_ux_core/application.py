from __future__ import annotations

from pathlib import Path
from threading import RLock

from .knowledge import load_knowledge_cards
from .models import (
    GuideQuestion,
    InterviewSession,
    KnowledgeCard,
    ResearchBrief,
)
from .orchestrator import InterviewOrchestrator


class SessionNotFoundError(KeyError):
    pass


class InterviewApplication:
    """In-memory application layer around the provider-neutral interview core.

    The HTTP layer, a future ASR client, and tests all call the same methods.
    Replacing the in-memory session store with a database should not change the
    interview orchestration contract.
    """

    def __init__(
        self,
        brief: ResearchBrief,
        guide: list[GuideQuestion],
        knowledge_cards: list[KnowledgeCard] | None = None,
    ) -> None:
        self.brief = brief
        self.guide = sorted(guide, key=lambda item: item.order)
        self.engine = InterviewOrchestrator(
            brief=brief,
            guide=self.guide,
            knowledge_cards=knowledge_cards,
        )
        self._sessions: dict[str, InterviewSession] = {}
        self._lock = RLock()

    def study_payload(self) -> dict:
        return {
            "brief": self.brief.model_dump(mode="json"),
            "guide": [question.model_dump(mode="json") for question in self.guide],
        }

    def create_session(self) -> dict:
        with self._lock:
            session = self.engine.start()
            self._sessions[session.id] = session
            return self._session_payload(session)

    def get_session(self, session_id: str) -> dict:
        with self._lock:
            session = self._require_session(session_id)
            return self._session_payload(session)

    def submit_answer(self, session_id: str, final_transcript: str) -> dict:
        with self._lock:
            session = self._require_session(session_id)
            decision = self.engine.submit_answer(session, final_transcript)
            return {
                "decision": decision.model_dump(mode="json"),
                "session": self._session_payload(session),
            }

    def _require_session(self, session_id: str) -> InterviewSession:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise SessionNotFoundError(session_id) from exc

    def _session_payload(self, session: InterviewSession) -> dict:
        current_order = (
            self.guide[session.current_guide_index].order
            if session.current_question is not None
            else len(self.guide)
        )
        return {
            **session.model_dump(mode="json"),
            "current_guide_order": current_order,
            "guide_question_count": len(self.guide),
            "turn_count": len(session.turns),
        }


def build_demo_application(project_root: str | Path) -> InterviewApplication:
    project_root = Path(project_root)
    cards = load_knowledge_cards(project_root / "knowledge" / "fridge_cards.json")
    brief = ResearchBrief(
        goal="了解用户对冷藏室温度分布的真实体验",
        target_user="家庭冰箱主要使用者",
        research_questions=["用户在什么情境下感受到温度不均？"],
        product_scope="refrigerator",
    )
    guide = [
        GuideQuestion(
            text="最近使用冰箱时，有没有让你困扰的温度问题？",
            intent="发现温度相关问题",
            research_question_id="rq_1",
            order=1,
            max_followups=1,
        ),
        GuideQuestion(
            text="这个问题对你保存食物造成了什么影响？",
            intent="理解结果和严重性",
            research_question_id="rq_1",
            order=2,
            max_followups=0,
        ),
    ]
    return InterviewApplication(brief=brief, guide=guide, knowledge_cards=cards)
