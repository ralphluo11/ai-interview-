from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    path: str
    message: str
    severity: str = "error"


@dataclass(frozen=True)
class ResolvedHighlight:
    highlight_id: str
    participant_id: str
    transcript_id: str
    turn_id: str
    quote: str


@dataclass(frozen=True)
class ValidationResult:
    issues: list[ValidationIssue]
    resolved_highlights: dict[str, ResolvedHighlight]
    theme_participant_counts: dict[str, int]

    @property
    def passed(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


def _duplicates(values: list[str]) -> set[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        else:
            seen.add(value)
    return duplicates


def _resolve_quote(text: str, start_anchor: str, end_anchor: str) -> tuple[str | None, str | None]:
    if not start_anchor or not end_anchor:
        return None, "ANCHOR_NOT_FOUND"
    if text.count(start_anchor) != 1 or text.count(end_anchor) != 1:
        code = "ANCHOR_NOT_FOUND" if start_anchor not in text or end_anchor not in text else "ANCHOR_AMBIGUOUS"
        return None, code
    start = text.index(start_anchor)
    if start_anchor == end_anchor:
        return start_anchor, None
    end = text.index(end_anchor, start + len(start_anchor)) if end_anchor in text[start + len(start_anchor):] else -1
    if end < 0:
        return None, "ANCHOR_ORDER_INVALID"
    return text[start : end + len(end_anchor)], None


def _uses_group_language(text: str) -> bool:
    lowered = text.lower()
    markers = ("用户", "受访者们", "多数", "大多数", "普遍", "users", "participants", "most people", "generally")
    return any(marker in lowered for marker in markers)


def validate_pipeline(payload: dict[str, Any]) -> ValidationResult:
    """Validate the evidence graph without making semantic LLM judgements."""

    issues: list[ValidationIssue] = []
    resolved: dict[str, ResolvedHighlight] = {}

    transcripts = {item["transcript_id"]: item for item in payload.get("transcripts", [])}
    highlights = payload.get("highlights", [])
    themes = payload.get("themes", [])
    insights = payload.get("insights", [])
    judgements = payload.get("judgements", [])

    for kind, items, key in (
        ("highlight", highlights, "highlight_id"),
        ("theme", themes, "theme_id"),
        ("insight", insights, "insight_id"),
    ):
        for duplicate in _duplicates([item.get(key, "") for item in items]):
            issues.append(ValidationIssue("DUPLICATE_ID", f"{kind}.{duplicate}", f"Duplicate {kind} ID."))

    for highlight in highlights:
        hid = highlight.get("highlight_id", "")
        path = f"highlights.{hid}"
        transcript = transcripts.get(highlight.get("transcript_id"))
        if transcript is None:
            issues.append(ValidationIssue("SOURCE_NOT_FOUND", path, "Referenced transcript does not exist."))
            continue
        if transcript.get("participant_id") != highlight.get("participant_id"):
            issues.append(ValidationIssue("PARTICIPANT_MISMATCH", path, "Highlight participant does not match transcript."))
        turn = next((item for item in transcript.get("turns", []) if item.get("turn_id") == highlight.get("turn_id")), None)
        if turn is None:
            issues.append(ValidationIssue("SOURCE_NOT_FOUND", path, "Referenced turn does not exist."))
            continue
        if turn.get("speaker") != "participant":
            issues.append(ValidationIssue("TURN_NOT_PARTICIPANT", path, "Evidence must come from a participant turn."))
            continue
        quote, error = _resolve_quote(turn.get("text", ""), highlight.get("start_anchor", ""), highlight.get("end_anchor", ""))
        if error:
            issues.append(ValidationIssue(error, path, "Highlight anchors do not uniquely resolve to source text."))
            continue
        resolved[hid] = ResolvedHighlight(
            highlight_id=hid,
            participant_id=highlight.get("participant_id", ""),
            transcript_id=highlight.get("transcript_id", ""),
            turn_id=highlight.get("turn_id", ""),
            quote=quote or "",
        )

    highlight_ids = {item.get("highlight_id") for item in highlights}
    themes_by_id = {item.get("theme_id"): item for item in themes}
    theme_counts: dict[str, int] = {}
    for theme in themes:
        tid = theme.get("theme_id", "")
        refs = theme.get("supporting_highlight_ids", []) + theme.get("negative_case_highlight_ids", [])
        for ref in refs:
            if ref not in highlight_ids:
                issues.append(ValidationIssue("THEME_HIGHLIGHT_NOT_FOUND", f"themes.{tid}", f"Unknown highlight {ref}."))
        participants = {
            resolved[ref].participant_id
            for ref in theme.get("supporting_highlight_ids", [])
            if ref in resolved
        }
        theme_counts[tid] = len(participants)
        if len(participants) == 1 and theme.get("status") != "candidate":
            issues.append(ValidationIssue("SINGLE_PARTICIPANT_THEME", f"themes.{tid}", "A one-participant theme must remain a candidate.", "warning"))

    insight_ids = {item.get("insight_id") for item in insights}
    judgements_by_id = {item.get("insight_id"): item for item in judgements}
    for insight in insights:
        iid = insight.get("insight_id", "")
        path = f"insights.{iid}"
        theme = themes_by_id.get(insight.get("theme_id"))
        if theme is None:
            issues.append(ValidationIssue("INSIGHT_THEME_NOT_FOUND", path, "Referenced theme does not exist."))
            continue
        allowed_refs = set(theme.get("supporting_highlight_ids", []) + theme.get("negative_case_highlight_ids", []))
        insight_refs = insight.get("supporting_highlight_ids", []) + insight.get("contradicting_highlight_ids", [])
        for ref in insight_refs:
            if ref not in highlight_ids:
                issues.append(ValidationIssue("INSIGHT_HIGHLIGHT_NOT_FOUND", path, f"Unknown highlight {ref}."))
            elif ref not in allowed_refs:
                issues.append(ValidationIssue("INSIGHT_EVIDENCE_OUTSIDE_THEME", path, f"Highlight {ref} is outside theme evidence."))
        actual_count = len({resolved[ref].participant_id for ref in insight.get("supporting_highlight_ids", []) if ref in resolved})
        if insight.get("participant_count") != actual_count:
            issues.append(ValidationIssue("PARTICIPANT_COUNT_MISMATCH", path, f"Expected deterministic count {actual_count}."))
        if actual_count == 1 and _uses_group_language(insight.get("statement", "")):
            issues.append(ValidationIssue("OVERGENERALIZED_SINGLE_PARTICIPANT", path, "Group-level wording is not supported by one participant."))
        if iid not in judgements_by_id:
            issues.append(ValidationIssue("JUDGEMENT_NOT_FOUND", path, "Insight has no semantic judgement."))

    report = payload.get("report", {})
    for iid in report.get("insight_ids", []):
        if iid not in insight_ids:
            issues.append(ValidationIssue("REPORT_INSIGHT_NOT_FOUND", "report", f"Unknown insight {iid}."))
        elif judgements_by_id.get(iid, {}).get("verdict") != "pass":
            issues.append(ValidationIssue("REPORT_INSIGHT_NOT_APPROVED", "report", f"Insight {iid} has not passed review."))

    return ValidationResult(issues=issues, resolved_highlights=resolved, theme_participant_counts=theme_counts)


def build_traceability_map(payload: dict[str, Any], result: ValidationResult) -> dict[str, Any]:
    """Create the inspectable Report → Insight → Theme → Highlight → Quote graph."""

    themes = {item["theme_id"]: item for item in payload.get("themes", [])}
    insights = {item["insight_id"]: item for item in payload.get("insights", [])}
    trace: dict[str, Any] = {}
    for iid in payload.get("report", {}).get("insight_ids", []):
        insight = insights.get(iid)
        if insight is None:
            continue
        theme = themes.get(insight.get("theme_id"), {})
        refs = insight.get("supporting_highlight_ids", []) + insight.get("contradicting_highlight_ids", [])
        trace[iid] = {
            "theme_id": theme.get("theme_id"),
            "participant_count": insight.get("participant_count"),
            "evidence": [result.resolved_highlights[ref].__dict__ for ref in refs if ref in result.resolved_highlights],
        }
    return trace
