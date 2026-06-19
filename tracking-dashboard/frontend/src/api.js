const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(Array.isArray(detail.detail) ? detail.detail.join(" ") : detail.detail || response.statusText);
  }

  return response.json();
}

export function parseTask(userQuery) {
  return request("/api/parse-task", {
    method: "POST",
    body: JSON.stringify({ user_query: userQuery }),
  });
}

export function clarifyTask({ pending_plan_id, answer, selected_candidate_id }) {
  return request("/api/clarify-task", {
    method: "POST",
    body: JSON.stringify({
      pending_plan_id,
      answer: answer || null,
      selected_candidate_id: selected_candidate_id || null,
    }),
  });
}

export function createCardFromProposal(proposal) {
  return request("/api/cards", {
    method: "POST",
    body: JSON.stringify({
      card_type: proposal.card_type,
      title: proposal.title,
      source_type: proposal.source_type,
      connector: proposal.connector,
      source_config: proposal.required_fields,
      metrics: proposal.metrics,
      visualization: proposal.visualization,
      alert_rules: [],
    }),
  });
}

export function listCards(includeArchived = false) {
  const suffix = includeArchived ? "?include_archived=true" : "";
  return request(`/api/cards${suffix}`);
}

export function refreshCard(cardId) {
  return request(`/api/cards/${cardId}/refresh`, { method: "POST" });
}

export function archiveCard(cardId) {
  return request(`/api/cards/${cardId}`, { method: "DELETE" });
}

export function updateCard(cardId, payload) {
  return request(`/api/cards/${cardId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
