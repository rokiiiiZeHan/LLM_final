import { useEffect, useMemo, useState } from "react";

import { archiveCard, createCardFromProposal, listCards, parseTask, refreshCard, updateCard } from "./api.js";
import { Dashboard } from "./components/Dashboard.jsx";

const quickStarts = [
  "追踪海南到石家庄的机票价格",
  "看最近一周 Python GitHub 热门项目",
  "跟踪 Leclerc 最近的 F1 圈速",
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

function AssistantMessage({ message, loading, onConfirmProposal, onDismissProposals }) {
  return (
    <div className={`message ${message.role}`}>
      <p>{message.text}</p>

      {message.questions?.length ? (
        <div className="questionStack">
          {message.questions.map((question) => (
            <span key={question}>{question}</span>
          ))}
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
                <span>{proposal.connector}</span>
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
    </div>
  );
}

function PresetCatalog({ onCreatePreset, loading }) {
  return (
    <section className="presetCatalog">
      <div className="drawerSectionHeader">
        <div>
          <p className="eyebrow">Connector presets</p>
          <h3>Direct connector cards</h3>
        </div>
      </div>
      <div className="presetList">
        {connectorPresets.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className="presetCard"
            disabled={loading}
            onClick={() => onCreatePreset(preset)}
          >
            <strong>{preset.title}</strong>
            <span>{preset.description}</span>
            <small>{preset.connector}</small>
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
            <p className="eyebrow">AI planner</p>
            <h2>Plan a new tracking card</h2>
          </div>
          <button type="button" className="closeButton" onClick={onClose}>
            Close
          </button>
        </div>

        <PresetCatalog onCreatePreset={onCreatePreset} loading={loading} />

        <div className="quickRow drawerQuickRow">
          {quickStarts.map((item) => (
            <button key={item} type="button" className="chipButton" onClick={() => onQuickStart(item)}>
              {item}
            </button>
          ))}
        </div>

        <div className="chatStream">
          {messages.map((message) => (
            <AssistantMessage
              key={message.id}
              message={message}
              loading={loading}
              onConfirmProposal={onConfirmProposal}
              onDismissProposals={onDismissProposals}
            />
          ))}
        </div>

        <div className="composer">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Tell the assistant what to track. Example: Track Hainan to Shijiazhuang flights on August 20."
          />
          <button type="button" className="primaryButton" disabled={loading} onClick={onSend}>
            {loading ? "Planning" : "Send"}
          </button>
        </div>
      </aside>
    </div>
  );
}

function countByConnector(cards, connector) {
  return cards.filter((card) => card.connector === connector).length;
}

export default function App() {
  const [cards, setCards] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [input, setInput] = useState("");
  const [conversationContext, setConversationContext] = useState("");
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

  async function runPlanner(visibleText, contextText = conversationContext) {
    const userText = visibleText.trim();
    if (!userText) return;

    const nextQuery = contextText ? `${contextText}. Additional info: ${userText}` : userText;
    setMessages((current) => [...current, { id: crypto.randomUUID(), role: "user", text: userText }]);
    setInput("");
    setLoading(true);
    setError("");

    try {
      const result = await parseTask(nextQuery);
      setConversationContext(nextQuery);

      if (result.needs_clarification) {
        setMessages((current) => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            text: result.message,
            questions: result.clarification_questions,
          },
        ]);
        return;
      }

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          text: result.message,
          proposals: result.proposals,
        },
      ]);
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
      setConversationContext("");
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
        onQuickStart={(text) => runPlanner(text, "")}
        onConfirmProposal={createFromProposal}
        onDismissProposals={dismissProposals}
        onCreatePreset={createFromProposal}
      />
    </main>
  );
}
