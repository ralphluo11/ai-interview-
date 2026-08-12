const state = {
  sessionId: null,
  busy: false,
};

const welcomeView = document.querySelector("#welcome-view");
const questionView = document.querySelector("#question-view");
const completeView = document.querySelector("#complete-view");
const questionText = document.querySelector("#question-text");
const progressLabel = document.querySelector("#progress-label");
const progressFill = document.querySelector("#progress-fill");
const answerInput = document.querySelector("#answer-input");
const startButton = document.querySelector("#start-button");
const submitButton = document.querySelector("#submit-button");
const restartButton = document.querySelector("#restart-button");
const errorMessage = document.querySelector("#error-message");
const tracePanel = document.querySelector("#trace-panel");

const debugEnabled = new URLSearchParams(window.location.search).get("debug") === "1";
tracePanel.hidden = !debugEnabled;

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "request_failed");
  }
  return payload;
}

function setBusy(isBusy) {
  state.busy = isBusy;
  startButton.disabled = isBusy;
  submitButton.disabled = isBusy;
  submitButton.textContent = isBusy ? "正在生成下一问…" : "提交回答";
}

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function clearError() {
  errorMessage.hidden = true;
  errorMessage.textContent = "";
}

function renderSession(session) {
  if (session.status === "completed") {
    welcomeView.hidden = true;
    questionView.hidden = true;
    completeView.hidden = false;
    return;
  }

  welcomeView.hidden = true;
  completeView.hidden = true;
  questionView.hidden = false;
  questionText.textContent = session.current_question;
  progressLabel.textContent =
    `主题问题 ${session.current_guide_order} / ${session.guide_question_count}`;
  const ratio = session.current_guide_order / session.guide_question_count;
  progressFill.style.width = `${Math.max(8, ratio * 100)}%`;
  answerInput.value = "";
  answerInput.focus();
}

function renderTrace(decision) {
  if (!debugEnabled) return;
  if (!decision) {
    document.querySelector("#trace-source").textContent = "—";
    document.querySelector("#trace-signal").textContent = "—";
    document.querySelector("#trace-gap").textContent = "—";
    document.querySelector("#trace-cards").textContent = "—";
    document.querySelector("#trace-fallback").textContent = "—";
    return;
  }
  document.querySelector("#trace-source").textContent =
    decision.question_source || "—";
  document.querySelector("#trace-signal").textContent =
    decision.detected_signal || "—";
  document.querySelector("#trace-gap").textContent =
    decision.information_gap || "—";
  document.querySelector("#trace-cards").textContent =
    decision.retrieved_card_ids?.join(", ") || "—";
  document.querySelector("#trace-fallback").textContent =
    decision.fallback_reason || "—";
}

async function startInterview() {
  if (state.busy) return;
  setBusy(true);
  clearError();
  try {
    const session = await request("/api/sessions", {
      method: "POST",
      body: "{}",
    });
    state.sessionId = session.id;
    renderSession(session);
  } catch (error) {
    showError(`无法开始访谈：${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function submitAnswer() {
  if (state.busy) return;
  clearError();
  const finalTranscript = answerInput.value.trim();
  if (!finalTranscript) {
    showError("请先输入回答。");
    answerInput.focus();
    return;
  }

  setBusy(true);
  try {
    const result = await request(
      `/api/sessions/${state.sessionId}/answers`,
      {
        method: "POST",
        body: JSON.stringify({ final_transcript: finalTranscript }),
      },
    );
    renderTrace(result.decision);
    renderSession(result.session);
  } catch (error) {
    showError(`提交失败：${error.message}`);
  } finally {
    setBusy(false);
  }
}

function resetInterview() {
  state.sessionId = null;
  completeView.hidden = true;
  questionView.hidden = true;
  welcomeView.hidden = false;
  answerInput.value = "";
  renderTrace(null);
}

startButton.addEventListener("click", startInterview);
submitButton.addEventListener("click", submitAnswer);
restartButton.addEventListener("click", resetInterview);
answerInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    submitAnswer();
  }
});
