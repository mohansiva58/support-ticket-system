export const CATEGORIES = ["billing", "technical", "account", "general"];
export const PRIORITIES = ["low", "medium", "high", "critical"];
export const STATUSES = ["open", "in_progress", "resolved", "closed"];

export const label = (value) =>
  value.charAt(0).toUpperCase() + value.slice(1).replace("_", " ");
