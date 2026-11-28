import { useCallback, useState } from "react";
import FilterBar from "./components/FilterBar.jsx";
import StatsDashboard from "./components/StatsDashboard.jsx";
import TicketForm from "./components/TicketForm.jsx";
import TicketList from "./components/TicketList.jsx";

const EMPTY_FILTERS = { search: "", category: "", priority: "", status: "" };

export default function App() {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  // Bumped whenever ticket data changes so the list and stats refetch.
  const [refreshKey, setRefreshKey] = useState(0);

  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);
  const updateFilter = (name, value) =>
    setFilters((prev) => ({ ...prev, [name]: value }));

  return (
    <div className="layout">
      <header>
        <h1>Support Tickets</h1>
      </header>

      <aside>
        <TicketForm onCreated={refresh} />
        <StatsDashboard refreshKey={refreshKey} />
      </aside>

      <main>
        <h2>Tickets</h2>
        <FilterBar filters={filters} onChange={updateFilter} />
        <TicketList filters={filters} refreshKey={refreshKey} onChanged={refresh} />
      </main>
    </div>
  );
}
