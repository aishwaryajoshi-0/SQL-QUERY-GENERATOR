import { useState } from "react";

export default function QueryInput({ onSubmit, loading }) {
  const [question, setQuestion] = useState("");

  const submit = () => {
    const value = question.trim();
    if (value && !loading) onSubmit(value);
  };

  const handleKey = (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="query-input-wrapper">
      <label htmlFor="query-input">Natural Language Question</label>
      <textarea
        className="query-textarea"
        id="query-input"
        rows={3}
        placeholder='e.g. "Show top 5 customers by total purchases"'
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={handleKey}
      />
      <button
        className="btn-generate"
        disabled={loading || !question.trim()}
        onClick={submit}
        type="button"
      >
        {loading ? "Generating..." : "Generate SQL Ctrl+Enter"}
      </button>
    </div>
  );
}
