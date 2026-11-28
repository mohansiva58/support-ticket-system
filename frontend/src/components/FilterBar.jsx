import { CATEGORIES, PRIORITIES, STATUSES, label } from "../constants.js";

function Select({ name, allLabel, value, options, onChange }) {
  return (
    <select
      aria-label={`Filter by ${name}`}
      value={value}
      onChange={(e) => onChange(name, e.target.value)}
    >
      <option value="">{allLabel}</option>
      {options.map((option) => (
        <option key={option} value={option}>
          {label(option)}
        </option>
      ))}
    </select>
  );
}

export default function FilterBar({ filters, onChange }) {
  return (
    <div className="filter-bar">
      <input
        type="search"
        aria-label="Search tickets"
        placeholder="Search title and description…"
        value={filters.search}
        onChange={(e) => onChange("search", e.target.value)}
      />
      <Select
        name="category"
        allLabel="All categories"
        value={filters.category}
        options={CATEGORIES}
        onChange={onChange}
      />
      <Select
        name="priority"
        allLabel="All priorities"
        value={filters.priority}
        options={PRIORITIES}
        onChange={onChange}
      />
      <Select
        name="status"
        allLabel="All statuses"
        value={filters.status}
        options={STATUSES}
        onChange={onChange}
      />
    </div>
  );
}
