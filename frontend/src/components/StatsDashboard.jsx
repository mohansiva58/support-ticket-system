import { useEffect, useState } from "react";
import { getStats } from "../api.js";
import { CATEGORIES, PRIORITIES, label } from "../constants.js";

function Metric({ name, value }) {
  return (
    <div className="metric">
      <span className="metric-value">{value}</span>
      <span className="metric-name">{name}</span>
    </div>
  );
}

function Breakdown({ title, keys, counts, total }) {
  return (
    <div className="breakdown">
      <h3>{title}</h3>
      <ul>
        {keys.map((key) => {
          const count = counts[key] ?? 0;
          const width = total ? (count / total) * 100 : 0;
          return (
            <li key={key}>
              <span className="breakdown-label">{label(key)}</span>
              <span className="bar">
                <span className={`bar-fill fill-${key}`} style={{ width: `${width}%` }} />
              </span>
              <span className="breakdown-count">{count}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function StatsDashboard({ refreshKey }) {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getStats(controller.signal)
      .then((data) => {
        setStats(data);
        setError("");
      })
      .catch((err) => {
        if (err.name !== "AbortError") setError(err.message);
      });
    return () => controller.abort();
  }, [refreshKey]);

  return (
    <section className="card stats" aria-label="Statistics">
      <h2>Dashboard</h2>
      {error && (
        <p className="error" role="alert">
          Could not load stats: {error}
        </p>
      )}
      {!stats && !error && <p className="muted">Loading stats…</p>}
      {stats && (
        <>
          <div className="metrics">
            <Metric name="Total tickets" value={stats.total_tickets} />
            <Metric name="Open tickets" value={stats.open_tickets} />
            <Metric name="Avg per day" value={stats.avg_tickets_per_day} />
          </div>
          <Breakdown
            title="By priority"
            keys={PRIORITIES}
            counts={stats.priority_breakdown}
            total={stats.total_tickets}
          />
          <Breakdown
            title="By category"
            keys={CATEGORIES}
            counts={stats.category_breakdown}
            total={stats.total_tickets}
          />
        </>
      )}
    </section>
  );
}
