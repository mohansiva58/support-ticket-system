import { useState } from "react";
import { updateTicket } from "../api.js";
import { STATUSES, label } from "../constants.js";

const PREVIEW_LENGTH = 140;

const truncate = (text) =>
  text.length > PREVIEW_LENGTH ? `${text.slice(0, PREVIEW_LENGTH).trimEnd()}…` : text;

export default function TicketCard({ ticket, onChanged }) {
  const [expanded, setExpanded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const changeStatus = async (status) => {
    setSaving(true);
    setError("");
    try {
      await updateTicket(ticket.id, { status });
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <li className={`card ticket ${expanded ? "expanded" : ""}`}>
      <button
        type="button"
        className="ticket-summary"
        aria-expanded={expanded}
        onClick={() => setExpanded((value) => !value)}
      >
        <span className="ticket-title">{ticket.title}</span>
        <span className="ticket-desc">
          {expanded ? ticket.description : truncate(ticket.description)}
        </span>
        <span className="ticket-meta">
          <span className={`badge cat-${ticket.category}`}>{label(ticket.category)}</span>
          <span className={`badge pri-${ticket.priority}`}>{label(ticket.priority)}</span>
          <span className={`badge st-${ticket.status}`}>{label(ticket.status)}</span>
          <time dateTime={ticket.created_at}>
            {new Date(ticket.created_at).toLocaleString()}
          </time>
        </span>
      </button>

      {expanded && (
        <div className="ticket-actions">
          <label>
            Status
            <select
              value={ticket.status}
              disabled={saving}
              onChange={(e) => changeStatus(e.target.value)}
            >
              {STATUSES.map((value) => (
                <option key={value} value={value}>
                  {label(value)}
                </option>
              ))}
            </select>
          </label>
          {saving && <span className="spinner" />}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </div>
      )}
    </li>
  );
}
