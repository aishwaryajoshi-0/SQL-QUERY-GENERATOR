import { useEffect, useState } from "react";
import { fetchHistory } from "../api/client";

export default function HistoryList({ activeSessionId, refreshKey, onSelect }) {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetchHistory()
      .then((response) => setHistory(response.data.history || []))
      .catch(() => setHistory([]))
      .finally(() => setLoading(false));
  }, [activeSessionId, refreshKey]);

  const formatTime = (iso) => {
    const date = new Date(iso);
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  };

  return (
    <div className="history-list">
      {loading && <p className="history-empty">Loading history...</p>}
      {!loading && history.length === 0 && (
        <p className="history-empty">No history yet. Ask your first question.</p>
      )}
      {history.map((item) => (
        <button
          key={item.session_id}
          className={`history-item ${
            item.session_id === activeSessionId ? "active" : ""
          }`}
          onClick={() => onSelect(item.session_id)}
          type="button"
        >
          <span className="history-question">{item.question}</span>
          <span className="history-meta">
            <span className={`intent-tag ${item.intent || "SELECT"}`}>
              {item.intent || "SELECT"}
            </span>
            <span className="history-time">{formatTime(item.created_at)}</span>
            {item.was_executed && <span className="run-tag">run</span>}
          </span>
        </button>
      ))}
    </div>
  );
}
