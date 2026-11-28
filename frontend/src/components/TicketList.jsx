import { useEffect, useState } from "react";
import { listTickets } from "../api.js";
import useDebounce from "../hooks/useDebounce.js";
import TicketCard from "./TicketCard.jsx";

export default function TicketList({ filters, refreshKey, onChanged }) {
  const [tickets, setTickets] = useState(null);
  const [error, setError] = useState("");

  const search = useDebounce(filters.search.trim(), 300);
  const { category, priority, status } = filters;

  useEffect(() => {
    const controller = new AbortController();
    listTickets({ category, priority, status, search }, controller.signal)
      .then((data) => {
        setTickets(data);
        setError("");
      })
      .catch((err) => {
        if (err.name !== "AbortError") setError(err.message);
      });
    return () => controller.abort();
  }, [category, priority, status, search, refreshKey]);

  if (error) {
    return (
      <p className="error" role="alert">
        Could not load tickets: {error}
      </p>
    );
  }
  if (tickets === null) return <p className="muted">Loading tickets…</p>;
  if (tickets.length === 0) return <p className="muted">No tickets found.</p>;

  return (
    <ul className="ticket-list">
      {tickets.map((ticket) => (
        <TicketCard key={ticket.id} ticket={ticket} onChanged={onChanged} />
      ))}
    </ul>
  );
}
