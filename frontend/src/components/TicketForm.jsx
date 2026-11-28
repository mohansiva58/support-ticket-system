import { useCallback, useEffect, useRef, useState } from "react";
import { classifyDescription, createTicket } from "../api.js";
import { CATEGORIES, PRIORITIES, label } from "../constants.js";
import useDebounce from "../hooks/useDebounce.js";

const MIN_CLASSIFY_LENGTH = 15;
const DEFAULT_CATEGORY = "general";
const DEFAULT_PRIORITY = "medium";

export default function TicketForm({ onCreated }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState(DEFAULT_CATEGORY);
  const [priority, setPriority] = useState(DEFAULT_PRIORITY);
  // Fields the user changed by hand are never overwritten by a suggestion.
  const [edited, setEdited] = useState({ category: false, priority: false });
  // idle | loading | suggested | unavailable
  const [suggestionState, setSuggestionState] = useState("idle");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const lastClassified = useRef("");
  const controller = useRef(null);
  const editedRef = useRef(edited);
  editedRef.current = edited;

  const cancelClassify = useCallback(() => {
    controller.current?.abort();
    controller.current = null;
  }, []);

  const classify = useCallback(
    async (text) => {
      const trimmed = text.trim();
      if (trimmed.length < MIN_CLASSIFY_LENGTH) return;
      if (trimmed === lastClassified.current) return;
      lastClassified.current = trimmed;

      cancelClassify();
      const current = new AbortController();
      controller.current = current;
      setSuggestionState("loading");

      try {
        const result = await classifyDescription(trimmed, current.signal);
        if (current.signal.aborted) return;
        if (!result.suggested_category || !result.suggested_priority) {
          setSuggestionState("unavailable");
          return;
        }
        if (!editedRef.current.category) setCategory(result.suggested_category);
        if (!editedRef.current.priority) setPriority(result.suggested_priority);
        setSuggestionState("suggested");
      } catch {
        if (!current.signal.aborted) setSuggestionState("unavailable");
      }
    },
    [cancelClassify]
  );

  // Classify while the user types (debounced) ...
  const debouncedDescription = useDebounce(description, 800);
  useEffect(() => {
    classify(debouncedDescription);
  }, [debouncedDescription, classify]);

  useEffect(() => cancelClassify, [cancelClassify]);

  const handleCategory = (value) => {
    setCategory(value);
    setEdited((prev) => ({ ...prev, category: true }));
  };

  const handlePriority = (value) => {
    setPriority(value);
    setEdited((prev) => ({ ...prev, priority: true }));
  };

  const reset = () => {
    cancelClassify();
    lastClassified.current = "";
    setTitle("");
    setDescription("");
    setCategory(DEFAULT_CATEGORY);
    setPriority(DEFAULT_PRIORITY);
    setEdited({ category: false, priority: false });
    setSuggestionState("idle");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    // Submission never waits on the LLM.
    cancelClassify();
    try {
      const ticket = await createTicket({
        title: title.trim(),
        description: description.trim(),
        category,
        priority,
      });
      reset();
      onCreated(ticket);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const hint = {
    loading: "Analyzing your description…",
    suggested: "Category and priority were suggested by AI. You can change them.",
    unavailable: "AI suggestions are unavailable. Please choose manually.",
    idle: "",
  }[suggestionState];

  return (
    <form className="card ticket-form" onSubmit={handleSubmit}>
      <h2>Submit a ticket</h2>

      <label>
        Title
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={200}
          required
          placeholder="Short summary of the problem"
        />
      </label>

      <label>
        Description
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          onBlur={() => classify(description)}
          required
          rows={5}
          placeholder="Describe the problem in detail"
        />
      </label>

      <div className="row">
        <label>
          Category
          <select
            value={category}
            onChange={(e) => handleCategory(e.target.value)}
            disabled={suggestionState === "loading"}
          >
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {label(value)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select
            value={priority}
            onChange={(e) => handlePriority(e.target.value)}
            disabled={suggestionState === "loading"}
          >
            {PRIORITIES.map((value) => (
              <option key={value} value={value}>
                {label(value)}
              </option>
            ))}
          </select>
        </label>
      </div>

      {hint && (
        <p className={`hint hint-${suggestionState}`} role="status">
          {suggestionState === "loading" && <span className="spinner" />}
          {hint}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <button type="submit" disabled={submitting || !title.trim() || !description.trim()}>
        {submitting ? "Submitting…" : "Submit ticket"}
      </button>
    </form>
  );
}
