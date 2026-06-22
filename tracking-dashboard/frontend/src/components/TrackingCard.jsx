import { useMemo, useState } from "react";

function connectorTone(card) {
  if (card.connector === "weather_connector") return "toneBlue";
  if (card.connector === "github_trending_connector") return "tonePeach";
  if (card.connector === "f1_connector") return "toneMint";
  if (card.connector === "flight_price_connector") return "toneSky";
  return "toneNeutral";
}

function sourceLabel(card) {
  const effectiveSource = card.latest_data?.source_type || card.source_type;
  if (effectiveSource === "live" || effectiveSource === "live_json") return "Live source";
  if (effectiveSource === "verified" || effectiveSource === "verified_connector") return "Verified source";
  if (effectiveSource === "demo_fallback") return "Demo fallback";
  if (effectiveSource === "static_fixture") return "Static fixture";
  if (effectiveSource === "experimental_source") return "Experimental";
  return "Mock data";
}

function PrimaryStat({ card }) {
  const data = card.latest_data || {};
  if (data.current?.temperature_2m !== undefined) return <strong>{data.current.temperature_2m} C</strong>;
  if (data.current_points) return <strong>{data.current_points} pts</strong>;
  if (data.current_lowest_price) return <strong>{data.current_lowest_price} {data.currency}</strong>;
  if (data.total_count) return <strong>{data.total_count}</strong>;
  if (data.lap_count) return <strong>{data.lap_count} laps</strong>;
  if (data.article_count) return <strong>{data.article_count} articles</strong>;
  if (data.current_price) return <strong>{data.current_price}</strong>;
  return <strong>Created</strong>;
}

function MiniLineChart({ records, xKey, yKey, title }) {
  const data = records.filter((item) => typeof item?.[yKey] === "number");
  if (!data.length) return <div className="miniList">No chart data</div>;

  const width = 300;
  const height = 104;
  const values = data.map((item) => item[yKey]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const points = data
    .map((item, index) => {
      const x = data.length === 1 ? width / 2 : (index / (data.length - 1)) * width;
      const y = height - ((item[yKey] - min) / range) * (height - 22) - 11;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <div className="viewPanel">
      {title ? <p className="viewCaption">{title}</p> : null}
      <svg className="miniChart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Trend chart">
        <polyline points={points} fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" />
        {data.map((item, index) => {
          const x = data.length === 1 ? width / 2 : (index / (data.length - 1)) * width;
          const y = height - ((item[yKey] - min) / range) * (height - 22) - 11;
          return <circle key={`${item[xKey] ?? index}-${index}`} cx={x} cy={y} r="4.5" />;
        })}
      </svg>
    </div>
  );
}

function MiniBarChart({ records, xKey, yKey, title }) {
  const data = records.filter((item) => typeof item?.[yKey] === "number");
  if (!data.length) return <div className="miniList">No ranking data</div>;
  const max = Math.max(...data.map((item) => item[yKey])) || 1;

  return (
    <div className="viewPanel">
      {title ? <p className="viewCaption">{title}</p> : null}
      <div className="barChart">
        {data.slice(0, 6).map((item, index) => (
          <div key={`${item[xKey] ?? index}`} className="barRow">
            <span className="barLabel">{renderCellValue(item[xKey])}</span>
            <div className="barTrack">
              <div className="barFill" style={{ width: `${Math.max(8, (item[yKey] / max) * 100)}%` }} />
            </div>
            <strong className="barValue">{item[yKey]}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}

function DataTable({ records, columns, emptyMessage = "No table data" }) {
  if (!records?.length || !columns?.length) return <div className="miniList">{emptyMessage}</div>;
  return (
    <div className="dataTableWrap">
      <table className="dataTable">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {records.slice(0, 8).map((record, rowIndex) => (
            <tr key={`${rowIndex}-${columns[0] ? record[columns[0]] : rowIndex}`}>
              {columns.map((column) => (
                <td key={column}>{renderCellValue(record[column])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DataList({ records, config }) {
  if (!records?.length || !config?.title_key) return <div className="miniList">No list data</div>;
  return (
    <div className="recordList">
      {records.slice(0, 6).map((record, index) => (
        <div key={`${record[config.title_key] ?? index}`} className="recordListItem">
          <strong>{renderCellValue(record[config.title_key])}</strong>
          {config.description_key ? <p>{renderCellValue(record[config.description_key])}</p> : null}
          {config.link_key && record[config.link_key] ? (
            <a href={record[config.link_key]} target="_blank" rel="noreferrer">
              Open link
            </a>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function MetricCards({ cards }) {
  if (!cards?.length) return null;
  return (
    <div className="metricCardGrid">
      {cards.map((item) => (
        <div key={item.key} className="metricCard">
          <span>{item.label}</span>
          <strong>
            {item.value}
            {item.unit ? ` ${item.unit}` : ""}
          </strong>
        </div>
      ))}
    </div>
  );
}

function renderCellValue(value) {
  if (typeof value === "string" && /^https?:\/\//.test(value)) {
    return (
      <a href={value} target="_blank" rel="noreferrer">
        {value}
      </a>
    );
  }
  if (value === null || value === undefined || value === "") return "--";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function renderCardByViewSpec(card) {
  const dataSpec = card.latest_data?._data_spec;
  const viewSpec = card.latest_data?._view_spec;
  if (!dataSpec || !viewSpec) return null;

  const records = dataSpec.records || [];
  const chart = viewSpec.primary_chart;
  const table = viewSpec.table;
  const listConfig = viewSpec.list;
  const summaryCards = viewSpec.summary_cards || [];
  const emptyMessage = card.latest_data?.display_value || "No table data";

  if (viewSpec.view_type === "line_chart") {
    return (
      <>
        <MiniLineChart records={records} xKey={chart?.x_key} yKey={chart?.y_key} title={chart?.title} />
        <MetricCards cards={summaryCards} />
        {table?.columns?.length ? <DataTable records={records} columns={table.columns} /> : null}
      </>
    );
  }

  if (viewSpec.view_type === "composite") {
    return (
      <>
        {chart?.chart_type === "bar" ? (
          <MiniBarChart records={records} xKey={chart?.x_key} yKey={chart?.y_key} title={chart?.title} />
        ) : chart?.chart_type === "line" ? (
          <MiniLineChart records={records} xKey={chart?.x_key} yKey={chart?.y_key} title={chart?.title} />
        ) : null}
        <MetricCards cards={summaryCards} />
        {table?.columns?.length ? <DataTable records={records} columns={table.columns} /> : null}
      </>
    );
  }

  if (viewSpec.view_type === "table") {
    return <DataTable records={records} columns={table?.columns || []} emptyMessage={emptyMessage} />;
  }

  if (viewSpec.view_type === "list") {
    return <DataList records={records} config={listConfig} />;
  }

  if (viewSpec.view_type === "metric_cards") {
    return <MetricCards cards={summaryCards} />;
  }

  return null;
}

function LegacyTrendFallback({ card }) {
  const data = (card.history_data || [])
    .filter((item) => typeof item.metric_value === "number")
    .map((item) => ({
      [card.visualization.x_axis || "label"]: item.label,
      [card.visualization.y_axis || "value"]: item.metric_value,
    }));

  return (
    <MiniLineChart
      records={data}
      xKey={card.visualization.x_axis || "label"}
      yKey={card.visualization.y_axis || "value"}
      title="Fallback view"
    />
  );
}

function EditCardForm({ card, onSubmit, onCancel, saving }) {
  const [title, setTitle] = useState(card.title);
  const [schedule, setSchedule] = useState(card.schedule || "");
  const [sourceConfigText, setSourceConfigText] = useState(JSON.stringify(card.source_config, null, 2));
  const [error, setError] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    try {
      const parsed = JSON.parse(sourceConfigText);
      setError("");
      onSubmit({
        title,
        schedule: schedule || null,
        source_config: parsed,
      });
    } catch {
      setError("Source config must be valid JSON.");
    }
  }

  return (
    <form className="editForm" onSubmit={handleSubmit}>
      <label>
        <span>Title</span>
        <input value={title} onChange={(event) => setTitle(event.target.value)} />
      </label>
      <label>
        <span>Schedule</span>
        <input value={schedule} onChange={(event) => setSchedule(event.target.value)} placeholder="manual" />
      </label>
      <label>
        <span>Source config</span>
        <textarea value={sourceConfigText} onChange={(event) => setSourceConfigText(event.target.value)} />
      </label>
      {error ? <p className="cardWarning">{error}</p> : null}
      <div className="cardActionRow">
        <button type="submit" className="secondaryButton" disabled={saving}>
          {saving ? "Saving" : "Save"}
        </button>
        <button type="button" className="iconButton" disabled={saving} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function TrackingCard({ card, onRefresh, onArchive, onUpdate, busy }) {
  const updated = new Date(card.updated_at).toLocaleString();
  const sources = card.latest_data?._sources || [];
  const connectorErrors = card.latest_data?._connector_errors || [];
  const warnings = Array.from(
    new Set([...(card.latest_data?._view_spec?.warnings || []), ...(card.latest_data?._connector_warnings || [])].filter(Boolean)),
  );
  const [editing, setEditing] = useState(false);

  const renderedView = useMemo(() => renderCardByViewSpec(card), [card]);

  return (
    <article className={`trackingCard ${connectorTone(card)}`}>
      <div className="cardTopline">
        <span className="sourcePill">{sourceLabel(card)}</span>
        <span>{card.connector.replace("_connector", "")}</span>
      </div>

      <h3>{card.title}</h3>

      <div className="statRow">
        <div>
          <span>Latest data</span>
          <PrimaryStat card={card} />
        </div>
        <div className="cardActionRow">
          <button type="button" className="iconButton" disabled={busy} onClick={() => onRefresh(card.card_id)}>
            Refresh
          </button>
          <button type="button" className="iconButton" disabled={busy} onClick={() => setEditing((value) => !value)}>
            Edit
          </button>
          <button type="button" className="iconButton dangerButton" disabled={busy} onClick={() => onArchive(card.card_id)}>
            Archive
          </button>
        </div>
      </div>

      {editing ? (
        <EditCardForm
          card={card}
          saving={busy}
          onCancel={() => setEditing(false)}
          onSubmit={async (payload) => {
            const ok = await onUpdate(card.card_id, payload);
            if (ok) setEditing(false);
          }}
        />
      ) : renderedView ? (
        renderedView
      ) : (
        <LegacyTrendFallback card={card} />
      )}

      <p className="summaryText">{card.ai_summary}</p>
      {connectorErrors.length ? <p className="cardWarning">Connector fallback active</p> : null}
      {warnings.length ? <p className="cardWarning">{warnings[0]}</p> : null}

      <div className="tagRow">
        {card.metrics.slice(0, 4).map((metric) => (
          <span key={metric}>{metric}</span>
        ))}
      </div>

      {sources.length ? <p className="cardSource">{sources[0].title}</p> : null}
      <time>{updated}</time>
    </article>
  );
}
