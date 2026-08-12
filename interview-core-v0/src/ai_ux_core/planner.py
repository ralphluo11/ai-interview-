from __future__ import annotations

from .guardrail import QuestionGuardrail
from .models import (
    AnswerContext,
    DecisionAction,
    KnowledgeCard,
    KnowledgeMode,
    ProbeDecision,
    QuestionSource,
)
from .retrieval import CardRetriever


class ProbePlanner:
    def __init__(
        self,
        retriever: CardRetriever | None = None,
        guardrail: QuestionGuardrail | None = None,
    ) -> None:
        self.retriever = retriever or CardRetriever()
        self.guardrail = guardrail or QuestionGuardrail()

    def plan(
        self,
        context: AnswerContext,
        cards: list[KnowledgeCard],
    ) -> ProbeDecision:
        if context.session.followup_depth >= context.guide_question.max_followups:
            return ProbeDecision(
                action=DecisionAction.NEXT_GUIDE_QUESTION,
                question_source=QuestionSource.GUIDE,
                fallback_reason="max_followup_depth_reached",
            )

        if context.brief.knowledge_mode == KnowledgeMode.KNOWLEDGE_ENHANCED:
            knowledge_decision = self._knowledge_probe(context, cards)
            if knowledge_decision is not None:
                return knowledge_decision

        return self._generic_probe(context)

    def _knowledge_probe(
        self,
        context: AnswerContext,
        cards: list[KnowledgeCard],
    ) -> ProbeDecision | None:
        hits = self.retriever.retrieve(
            answer=context.answer,
            cards=cards,
            product_scope=context.brief.product_scope,
        )
        if not hits:
            return None

        cards_by_id = {card.card_id: card for card in cards}
        card = cards_by_id[hits[0].card_id]
        available_questions = [
            question
            for question in card.neutral_probe_seeds
            if question not in context.session.used_probe_questions
        ]
        if not available_questions:
            return None

        question = available_questions[0]
        flags = self.guardrail.check(question)
        if flags:
            return None

        return ProbeDecision(
            action=DecisionAction.PROBE,
            question_source=QuestionSource.KNOWLEDGE,
            proposed_question=question,
            probe_intent="区分与当前产品信号相关的候选机制或使用情境",
            detected_signal=hits[0].matched_terms[0],
            retrieved_card_ids=[hit.card_id for hit in hits],
            candidate_hypotheses=card.candidate_hypotheses,
            information_gap=card.discriminating_evidence[0],
            retrieval_hits=hits,
        )

    def _generic_probe(self, context: AnswerContext) -> ProbeDecision:
        answer = context.answer.strip()
        if len(answer) < 12:
            question = "可以具体描述一次最近发生这种情况的经历吗？"
            intent = "补充具体事件和上下文"
        else:
            question = "当时最影响你使用体验的具体环节是什么？"
            intent = "识别最关键的体验影响点"

        flags = self.guardrail.check(question)
        return ProbeDecision(
            action=DecisionAction.PROBE,
            question_source=QuestionSource.GENERIC,
            proposed_question=question,
            probe_intent=intent,
            fallback_reason="no_approved_knowledge_match",
            guardrail_flags=flags,
        )

