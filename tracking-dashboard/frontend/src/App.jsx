import { useEffect, useMemo, useState } from "react";

import {
  archiveCard,
  cancelPendingPlan,
  clarifyTask,
  createCardFromProposal,
  discoverPageMonitorFields,
  listCards,
  parseTask,
  refreshCard,
  selectPageMonitorField,
  updateCard,
} from "./api.js";
import { Dashboard } from "./components/Dashboard.jsx";

const quickStarts = [
  "Track flight prices from Hainan to Shijiazhuang",
  "Show the latest Python GitHub trending repositories",
  "Track Leclerc's recent F1 laps",
];

const connectorPresets = [
  {
    id: "weather-singapore",
    card_type: "weather_forecast",
    title: "Singapore Weather Forecast",
    description: "Current weather and 7-day forecast from Open-Meteo.",
    connector: "weather_connector",
    source_type: "verified_connector",
    metrics: ["temperature", "humidity"],
    required_fields: {
      latitude: 1.3521,
      longitude: 103.8198,
      location_name: "Singapore",
    },
    visualization: {
      chart_type: "line",
      x_axis: "date",
      y_axis: "temperature",
    },
  },
  {
    id: "github-python",
    card_type: "github_weekly_trending",
    title: "GitHub Python Weekly Trending",
    description: "Top newly created Python repositories in the last 7 days.",
    connector: "github_trending_connector",
    source_type: "verified_connector",
    metrics: ["stars", "created_at", "language"],
    required_fields: {
      language: "Python",
      days: 7,
      limit: 5,
    },
    visualization: {
      chart_type: "bar",
      x_axis: "repository",
      y_axis: "stars",
    },
  },
  {
    id: "f1-leclerc-laps",
    card_type: "f1_lap_tracker",
    title: "Charles Leclerc Latest Laps",
    description: "Recent lap data from OpenF1 for driver number 16.",
    connector: "f1_connector",
    source_type: "verified_connector",
    metrics: ["lap_duration", "driver_number", "session_key"],
    required_fields: {
      driver_number: 16,
      session_key: "latest",
    },
    visualization: {
      chart_type: "line",
      x_axis: "lap",
      y_axis: "lap_duration",
    },
  },
];

function AssistantMessage({
  message,
  loading,
  onConfirmProposal,
  onDismissProposals,
  onCancelPending,
  onDiscoverFields,
  onSelectField,
  onSubmitClarification,
}) {
  const [clarificationAnswer, setClarificationAnswer] = useState("");
  const [selectedCandidateId, setSelectedCandidateId] = useState("");

  return (
    <div className={`message ${message.role}`}>
      <p>{message.text}</p>

      {message.meta?.length ? (
        <div className="proposalMetaRow">
          {message.meta.map((item) => (
            <span key={`${message.id}-${item}`}>{item}</span>
          ))}
        </div>
      ) : null}

      {message.questions?.length ? (
        <div className="questionStack">
          {message.questions.map((question) => (
            <span key={question}>{question}</span>
          ))}
        </div>
      ) : null}

      {message.resolverCandidates?.length ? (
        <div className="candidateStack">
          {message.resolverCandidates.map((candidate, index) => (
            <button
              key={`${message.id}-candidate-${index}`}
              type="button"
              className={`candidateCard ${selectedCandidateId === candidate.id ? "selected" : ""}`}
              disabled={loading}
              onClick={() => setSelectedCandidateId(candidate.id)}
            >
              <strong>{formatResolverCandidate(candidate)}</strong>
              <small>{formatResolverCandidateMeta(candidate)}</small>
            </button>
          ))}
        </div>
      ) : null}

      {message.fieldCandidatesDiscovered ? (
        message.fieldCandidates?.length ? (
          <div className="candidateStack">
            {message.fieldCandidates.map((candidate, index) => (
              <div key={`${message.id}-${candidate.id}`} className="fieldCandidateCard">
                <div className="fieldCandidateHeader">
                  <div>
                    <strong>{candidate.label || "Field"}</strong>
                    <p>{formatCandidateSummary(candidate)}</p>
                  </div>
                  <div className="fieldCandidateBadgeRow">
                    {index === 0 ? <span className="recommendedBadge">Recommended</span> : null}
                    <span className="confidenceBadge">{formatConfidence(candidate.confidence)}</span>
                  </div>
                </div>

                <div className="fieldCandidateMeta">
                  <span>Type: {candidate.metric_type || "unknown"}</span>
                  <span>Unit: {candidate.unit || "none"}</span>
                  {candidate.normalized_value !== null && candidate.normalized_value !== undefined ? (
                    <span>Normalized: {String(candidate.normalized_value)}</span>
                  ) : null}
                  <span>Source: {candidate.source_type || candidate.source || "html_text"}</span>
                </div>

                {candidate.context ? <p className="fieldCandidateContext">{candidate.context}</p> : null}
                {candidate.warning ? <p className="cardWarning">{candidate.warning}</p> : null}
                {candidate.selector_hint ? <p className="fieldCandidateHint">{candidate.selector_hint}</p> : null}
                {candidate.records?.length ? (
                  <div className="candidatePreviewList">
                    {candidate.records.slice(0, 3).map((record, previewIndex) => (
                      <div key={`${candidate.id}-preview-${previewIndex}`} className="candidatePreviewItem">
                        <strong>{formatRecordHeadline(record)}</strong>
                        <span>{formatRecordMeta(record)}</span>
                      </div>
                    ))}
                  </div>
                ) : null}

                <div className="proposalActions">
                  <button
                    type="button"
                    className="primaryButton"
                    disabled={loading}
                    onClick={() => onSelectField(message.pendingPlanId, candidate.id)}
                  >
                    Select this field
                  </button>
                  <button
                    type="button"
                    className="secondaryButton"
                    disabled={loading}
                    onClick={() => onCancelPending(message.pendingPlanId)}
                  >
                    Cancel current plan
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="candidateEmptyState">
            <strong>No field candidates found</strong>
            <p>Try another public page, or cancel this plan and restate the field you want to track.</p>
            <div className="proposalActions">
              <button
                type="button"
                className="secondaryButton"
                disabled={loading}
                onClick={() => onCancelPending(message.pendingPlanId)}
              >
                Cancel current plan
              </button>
            </div>
          </div>
        )
      ) : null}

      {message.resolverWarnings?.length ? (
        <div className="warningStack">
          {message.resolverWarnings.map((warning) => (
            <span key={warning}>{warning}</span>
          ))}
        </div>
      ) : null}

      {message.unsupportedReason ? <p className="proposalConfirmation">{message.unsupportedReason}</p> : null}

      {message.pageMonitorReady ? (
        <div className="proposalActions">
          <button
            type="button"
            className="primaryButton"
            disabled={loading}
            onClick={() => onDiscoverFields(message.pendingPlanId)}
          >
            {loading ? "Discovering" : "Discover fields"}
          </button>
          <button
            type="button"
            className="secondaryButton"
            disabled={loading}
            onClick={() => onCancelPending(message.pendingPlanId)}
          >
            Cancel current plan
          </button>
        </div>
      ) : null}

      {message.proposals?.length ? (
        <div className="proposalStack">
          {message.proposals.map((proposal) => (
            <div key={`${message.id}-${proposal.card_type}-${proposal.title}`} className="proposalCard">
              <div className="proposalHeader">
                <div>
                  <strong>{proposal.title}</strong>
                  <p>{proposal.description}</p>
                </div>
              </div>

              {proposal.visualization?.confirmation_text ? (
                <p className="proposalConfirmation">{proposal.visualization.confirmation_text}</p>
              ) : null}

              <div className="proposalMetaRow">
                {proposal.visualization?.expected_data_kind ? (
                  <span>Data: {proposal.visualization.expected_data_kind}</span>
                ) : null}
                {proposal.visualization?.expected_view_type ? (
                  <span>View: {proposal.visualization.expected_view_type}</span>
                ) : null}
              </div>

              <div className="tagRow">
                {proposal.metrics?.slice(0, 4).map((metric) => (
                  <span key={metric}>{metric}</span>
                ))}
              </div>

              <div className="proposalActions">
                <button
                  type="button"
                  className="primaryButton"
                  disabled={loading}
                  onClick={() => onConfirmProposal(proposal)}
                >
                  {loading ? "Creating" : "Confirm create"}
                </button>
                <button
                  type="button"
                  className="secondaryButton"
                  disabled={loading}
                  onClick={() => onDismissProposals(message.id)}
                >
                  Cancel
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {message.pendingPlanId && message.needsClarification ? (
        <div className="clarificationComposer">
          <textarea
            value={clarificationAnswer}
            onChange={(event) => setClarificationAnswer(event.target.value)}
            placeholder="Add the missing detail or choose a candidate above."
          />
          <div className="proposalActions">
            <button
              type="button"
              className="primaryButton"
              disabled={loading || (!clarificationAnswer.trim() && !selectedCandidateId)}
              onClick={() => {
                onSubmitClarification({
                  pendingPlanId: message.pendingPlanId,
                  answer: clarificationAnswer.trim(),
                  selectedCandidateId,
                });
                setClarificationAnswer("");
                setSelectedCandidateId("");
              }}
            >
              {loading ? "Submitting" : "Submit clarification"}
            </button>
            <button
              type="button"
              className="secondaryButton"
              disabled={loading}
              onClick={() => onCancelPending(message.pendingPlanId)}
            >
              Cancel current plan
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function PresetCatalog({ onCreatePreset, loading }) {
  const [expanded, setExpanded] = useState(false);
  const visiblePresets = expanded ? connectorPresets : connectorPresets.slice(0, 2);
  const hiddenCount = connectorPresets.length - 2;

  return (
    <section className="presetCatalog">
      <div className="drawerSectionHeader">
        <h3>Presets</h3>
        {hiddenCount > 0 ? (
          <button type="button" className="presetToggle" onClick={() => setExpanded((current) => !current)}>
            {expanded ? "Less" : `More presets (${hiddenCount})`}
          </button>
        ) : null}
      </div>
      <div className="presetList">
        {visiblePresets.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className="presetCard"
            disabled={loading}
            onClick={() => onCreatePreset(preset)}
          >
            <strong>{preset.title}</strong>
            <span>{preset.description}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

function ChatDrawer({
  open,
  onClose,
  messages,
  input,
  setInput,
  loading,
  onSend,
  onQuickStart,
  onConfirmProposal,
  onDismissProposals,
  onCancelPending,
  onDiscoverFields,
  onSelectField,
  onSubmitClarification,
  onCreatePreset,
}) {
  if (!open) return null;

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      onSend();
    }
  }

  return (
    <div className="drawerLayer">
      <button type="button" className="drawerScrim" onClick={onClose} aria-label="Close drawer" />
      <aside className="chatDrawer">
        <div className="drawerHeader">
          <div>
            <h2>AI Planner</h2>
            <p>Plan a tracking card</p>
          </div>
          <button type="button" className="closeButton" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="chatStream">
          {messages.map((message) => (
            <AssistantMessage
              key={message.id}
              message={message}
              loading={loading}
              onConfirmProposal={onConfirmProposal}
              onDismissProposals={onDismissProposals}
              onCancelPending={onCancelPending}
              onDiscoverFields={onDiscoverFields}
              onSelectField={onSelectField}
              onSubmitClarification={onSubmitClarification}
            />
          ))}
        </div>

        <div className="drawerComposerArea">
          <PresetCatalog onCreatePreset={onCreatePreset} loading={loading} />

          <div className="quickRow drawerQuickRow">
            {quickStarts.slice(0, 2).map((item) => (
              <button key={item} type="button" className="chipButton" onClick={() => onQuickStart(item)}>
                {item}
              </button>
            ))}
          </div>

          <div className="composer">
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="What do you want to track?"
            />
            <button type="button" className="primaryButton sendButton" disabled={loading || !input.trim()} onClick={onSend}>
              {loading ? "Planning" : "Send"}
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}

function countByConnector(cards, connector) {
  return cards.filter((card) => card.connector === connector).length;
}

function buildMessageMeta(result) {
  const meta = [];
  if (result.status === "needs_clarification") meta.push("Needs details");
  if (result.status === "ready_for_field_discovery") meta.push("Ready to inspect page");
  if (result.status === "unsupported") meta.push("Unsupported");
  if (result.resolver_status === "ambiguous") meta.push("Choose a match");
  return meta;
}

function formatResolverCandidate(candidate) {
  return (
    candidate.label ||
    candidate.location_name ||
    candidate.driver_name ||
    candidate.code ||
    candidate.country ||
    "Candidate"
  );
}

function formatResolverCandidateMeta(candidate) {
  const parts = [
    candidate.country,
    candidate.team,
    candidate.driver_number ? `#${candidate.driver_number}` : null,
    candidate.code,
  ].filter(Boolean);
  return parts.join(" · ") || "Needs confirmation";
}

function formatConfidence(value) {
  return `${Math.round(Number(value || 0) * 100)}%`;
}

function formatCandidateValue(value) {
  if (value === null || value === undefined || value === "") {
    return "No current value";
  }
  return String(value);
}

function formatCandidateSummary(candidate) {
  if (candidate.records?.length) {
    return formatRecordHeadline(candidate.records[0]);
  }
  if (candidate.metric_type === "record_list" && (!candidate.records || candidate.records.length === 0)) {
    return "No games scheduled today";
  }
  return formatCandidateValue(candidate.value);
}

function formatRecordHeadline(record) {
  if (!record) return "Preview unavailable";
  if (record.away_team && record.home_team) {
    const score =
      record.away_score !== null && record.away_score !== undefined && record.home_score !== null && record.home_score !== undefined
        ? ` | ${record.away_score} - ${record.home_score}`
        : "";
    return `${record.away_team} vs ${record.home_team}${score}`;
  }
  if (record.driver_name && record.team) {
    return `${record.driver_name} | ${record.team}`;
  }
  return Object.values(record).filter(Boolean).slice(0, 2).join(" | ") || "Preview unavailable";
}

function formatRecordMeta(record) {
  const parts = [record.status, record.date, record.game_time, record.box_score_link ? "Box score" : null].filter(Boolean);
  return parts.join(" | ") || "Structured record";
}

function buildAssistantMessage(result) {
  return {
    id: crypto.randomUUID(),
    role: "assistant",
    text: result.message,
    proposals: result.proposals,
    questions: result.clarification_questions,
    meta: buildMessageMeta(result),
    unsupportedReason: result.unsupported_reason,
    resolverCandidates: result.resolver_candidates,
    resolverWarnings: result.resolver_warnings,
    pendingPlanId: result.pending_plan_id,
    needsClarification: result.needs_clarification,
    pageMonitorReady:
      result.tracking_plan?.source_strategy === "page_monitor" &&
      result.tracking_plan?.source?.url &&
      result.tracking_plan?.extraction?.needs_field_discovery,
    fieldCandidates: [],
    fieldCandidatesDiscovered: false,
  };
}

function buildFieldCandidatesMessage(result) {
  return {
    id: crypto.randomUUID(),
    role: "assistant",
    text: result.message,
    meta: [`Response: ${result.status}`],
    pendingPlanId: result.pending_plan_id,
    fieldCandidates: result.field_candidates || [],
    fieldCandidatesDiscovered: true,
    needsClarification: false,
    pageMonitorReady: false,
  };
}

function formatPageMonitorError(error) {
  if (!error) return "Field discovery failed.";
  const reason = error.reason;
  const statusCode = error.statusCode;

  if (reason === "blocked_private_ip") {
    return "This URL resolves to a private/internal network address, so it was blocked for safety.";
  }
  if (reason === "blocked_localhost") {
    return "Localhost and internal-only hosts are blocked in safe page monitor mode.";
  }
  if (reason === "blocked_redirect_target") {
    return "The remote site redirected this request to a blocked non-public target.";
  }
  if (reason === "dns_resolution_failed") {
    return "The domain could not be resolved. Please check the URL.";
  }
  if (reason === "remote_blocked" || statusCode === 403 || statusCode === 429) {
    return "The remote site blocked this request or requires browser access. Try another public static page.";
  }
  if (reason === "remote_rate_limited") {
    return "The remote site rate-limited this request. Try again later or use another page.";
  }
  if (reason === "no_field_candidates") {
    return "No field candidates found. Try a page with visible text, tables, or static data.";
  }
  if (reason === "js_rendered_page") {
    return "This page appears to rely on JavaScript rendering, which is not supported in the safe page monitor mode.";
  }
  return error.message || "Field discovery failed.";
}

export default function App() {
  const [cards, setCards] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([
    {
      id: "welcome",
      role: "assistant",
      text: "Describe what you want to track. I will plan first, then wait for your confirmation before creating a card.",
    },
  ]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [busyCardId, setBusyCardId] = useState(null);
  const [activePendingPlanId, setActivePendingPlanId] = useState(null);

  useEffect(() => {
    loadCards(includeArchived);
  }, [includeArchived]);

  async function loadCards(showArchived = includeArchived) {
    try {
      const data = await listCards(showArchived);
      setCards(data);
    } catch (err) {
      setError(err.message);
    }
  }

  function syncPendingState(result) {
    const hasProposal = Array.isArray(result.proposals) && result.proposals.length > 0;
    const isTerminal =
      result.status === "unsupported" ||
      result.status === "cancelled" ||
      result.status === "expired" ||
      result.status === "ready" ||
      hasProposal;

    if (result.status === "needs_clarification" && result.pending_plan_id) {
      setActivePendingPlanId(result.pending_plan_id);
      return;
    }

    if (result.status === "ready_for_field_discovery" && result.pending_plan_id) {
      setActivePendingPlanId(result.pending_plan_id);
      return;
    }

    if (!isTerminal && result.pending_plan_id) {
      setActivePendingPlanId(result.pending_plan_id);
      return;
    }

    setActivePendingPlanId(null);
  }

  async function clearPendingPlan(pendingPlanId = activePendingPlanId, showMessage = true) {
    if (!pendingPlanId) return;
    setLoading(true);
    setError("");
    try {
      await cancelPendingPlan(pendingPlanId);
      setActivePendingPlanId(null);
      if (showMessage) {
        setMessages((current) => [
          ...current,
          { id: crypto.randomUUID(), role: "assistant", text: "Current pending tracking plan has been cancelled." },
        ]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function runPlanner(visibleText) {
    const userText = visibleText.trim();
    if (!userText) return;

    setMessages((current) => [...current, { id: crypto.randomUUID(), role: "user", text: userText }]);
    setInput("");
    setLoading(true);
    setError("");

    try {
      if (activePendingPlanId) {
        await cancelPendingPlan(activePendingPlanId);
        setActivePendingPlanId(null);
      }
      const result = await parseTask(userText);
      syncPendingState(result);
      setMessages((current) => [...current, buildAssistantMessage(result)]);
    } catch (err) {
      setError(err.message);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Planning failed: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function submitClarification({ pendingPlanId, answer, selectedCandidateId }) {
    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role: "user",
        text: answer || "Selected one candidate",
      },
    ]);
    setLoading(true);
    setError("");

    try {
      const result = await clarifyTask({
        pending_plan_id: pendingPlanId,
        answer,
        selected_candidate_id: selectedCandidateId,
      });
      syncPendingState(result);
      setMessages((current) => [...current, buildAssistantMessage(result)]);
    } catch (err) {
      setError(err.message);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Clarification failed: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleDiscoverFields(pendingPlanId) {
    setLoading(true);
    setError("");
    try {
      const result = await discoverPageMonitorFields({ pending_plan_id: pendingPlanId });
      if (result.pending_plan_id) {
        setActivePendingPlanId(result.pending_plan_id);
      }
      setMessages((current) => [...current, buildFieldCandidatesMessage(result)]);
    } catch (err) {
      const message = formatPageMonitorError(err);
      setError(message);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Field discovery failed: ${message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectField(pendingPlanId, fieldId) {
    setLoading(true);
    setError("");
    try {
      const result = await selectPageMonitorField({ pending_plan_id: pendingPlanId, field_id: fieldId });
      syncPendingState(result);
      setMessages((current) => [...current, buildAssistantMessage(result)]);
    } catch (err) {
      setError(err.message);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Field selection failed: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function dismissProposals(messageId) {
    setMessages((current) =>
      current.map((message) => (message.id === messageId ? { ...message, proposals: [] } : message))
    );
  }

  async function createFromProposal(proposal) {
    setLoading(true);
    setError("");

    try {
      const result = await createCardFromProposal(proposal);
      await loadCards(includeArchived);

      if (result.duplicate) {
        setMessages((current) => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            text: `A matching active card already exists: ${result.card.title}`,
          },
        ]);
        return;
      }

      setDrawerOpen(false);
      setActivePendingPlanId(null);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Created: ${result.card.title}` },
      ]);
    } catch (err) {
      setError(err.message);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", text: `Create failed: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleRefresh(cardId) {
    setBusyCardId(cardId);
    setError("");
    try {
      const result = await refreshCard(cardId);
      setCards((current) => current.map((card) => (card.card_id === cardId ? result.card : card)));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyCardId(null);
    }
  }

  async function handleArchive(cardId) {
    setBusyCardId(cardId);
    setError("");
    try {
      await archiveCard(cardId);
      await loadCards(includeArchived);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyCardId(null);
    }
  }

  async function handleUpdate(cardId, payload) {
    setBusyCardId(cardId);
    setError("");
    try {
      const result = await updateCard(cardId, payload);
      if (result.duplicate) {
        setError(`Another matching card already exists (card ${result.existing_card_id}).`);
        return false;
      }
      setCards((current) => current.map((card) => (card.card_id === cardId ? result.card : card)));
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusyCardId(null);
    }
  }

  const summary = useMemo(
    () => ({
      active: cards.filter((card) => !card.is_archived).length,
      weather: countByConnector(cards, "weather_connector"),
      github: countByConnector(cards, "github_trending_connector"),
      f1: countByConnector(cards, "f1_connector"),
      flight: countByConnector(cards, "flight_price_connector"),
      pageMonitor: countByConnector(cards, "page_monitor_connector"),
    }),
    [cards]
  );

  return (
    <main className="shell">
      <section className="workspace">
        <header className="appHeader">
          <div>
            <p className="eyebrow">Tracking dashboard</p>
            <h1>Records you care about</h1>
          </div>

          <div className="headerActions">
            <label className="togglePill">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(event) => setIncludeArchived(event.target.checked)}
              />
              <span>Show archived</span>
            </label>
            <button type="button" className="newTrackButton" onClick={() => setDrawerOpen(true)}>
              New tracking
            </button>
          </div>
        </header>

        <section className="summaryStrip summaryStripWide">
          <div className="summaryTile mint">
            <span>Active cards</span>
            <strong>{summary.active}</strong>
          </div>
          <div className="summaryTile blue">
            <span>Weather</span>
            <strong>{summary.weather}</strong>
          </div>
          <div className="summaryTile peach">
            <span>GitHub</span>
            <strong>{summary.github}</strong>
          </div>
          <div className="summaryTile sand">
            <span>F1</span>
            <strong>{summary.f1}</strong>
          </div>
          <div className="summaryTile sky">
            <span>Flight</span>
            <strong>{summary.flight}</strong>
          </div>
          <div className="summaryTile mint">
            <span>Web monitor</span>
            <strong>{summary.pageMonitor}</strong>
          </div>
        </section>

        {error ? <div className="errorBox">{error}</div> : null}

        <Dashboard
          cards={cards}
          includeArchived={includeArchived}
          onRefresh={handleRefresh}
          onArchive={handleArchive}
          onUpdate={handleUpdate}
          onCreate={() => setDrawerOpen(true)}
          busyCardId={busyCardId}
        />
      </section>

      <ChatDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        messages={messages}
        input={input}
        setInput={setInput}
        loading={loading}
        onSend={() => runPlanner(input)}
        onQuickStart={(text) => runPlanner(text)}
        onConfirmProposal={createFromProposal}
        onDismissProposals={dismissProposals}
        onCancelPending={clearPendingPlan}
        onDiscoverFields={handleDiscoverFields}
        onSelectField={handleSelectField}
        onSubmitClarification={submitClarification}
        onCreatePreset={createFromProposal}
      />
    </main>
  );
}
