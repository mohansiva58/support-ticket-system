const BASE = "/api/tickets/";

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = Object.entries(body)
        .map(([field, msgs]) => `${field}: ${[].concat(msgs).join(" ")}`)
        .join("; ");
    } catch {
      // Non-JSON error body: keep the generic message.
    }
    throw new Error(detail);
  }
  return response.json();
}

export function listTickets(filters = {}, signal) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });
  const query = params.toString();
  return request(query ? `${BASE}?${query}` : BASE, { signal });
}

export const createTicket = (ticket) =>
  request(BASE, { method: "POST", body: JSON.stringify(ticket) });

export const updateTicket = (id, changes) =>
  request(`${BASE}${id}/`, { method: "PATCH", body: JSON.stringify(changes) });

export const getStats = (signal) => request(`${BASE}stats/`, { signal });

export const classifyDescription = (description, signal) =>
  request(`${BASE}classify/`, {
    method: "POST",
    body: JSON.stringify({ description }),
    signal,
  });
