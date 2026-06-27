import { useState } from "react";
import "./App.css";
import {
  fetchSessionDetail,
  generateQuery,
  getApiErrorMessage,
} from "./api/client";
import AlternativeCard from "./components/AlternativeCard";
import HistoryList from "./components/HistoryList";
import QueryInput from "./components/QueryInput";
import ResultTable from "./components/ResultTable";
import SchemaBrowser from "./components/SchemaBrowser";

export default function App() {
  const [loading, setLoading] = useState(false);
  const [session, setSession] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const [sidebarTab, setSidebarTab] = useState("history");

  const handleGenerate = async (question) => {
    setLoading(true);
    setResult(null);
    setError(null);
    setSession(null);
    try {
      const response = await generateQuery(question);
      setSession(response.data);
      setHistoryRefresh((value) => value + 1);
    } catch (err) {
      setError(
        getApiErrorMessage(
          err,
          "Generation failed. Check your backend and API key.",
        ),
      );
    } finally {
      setLoading(false);
    }
  };

  const handleHistorySelect = async (sessionId) => {
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const response = await fetchSessionDetail(sessionId);
      const detail = response.data;
      setSession({
        session_id: detail.session_id,
        question: detail.question,
        intent: detail.intent,
        is_dml: detail.is_dml,
        alternatives: detail.alternatives || [],
        assumptions: detail.assumptions,
        recommendation: detail.recommendation,
      });
      if (detail.execution) {
        setResult({
          type: detail.execution.type,
          columns: Object.keys(detail.execution.result_preview?.[0] || {}),
          rows: detail.execution.result_preview || [],
          row_count: detail.execution.row_count,
          rows_affected: detail.execution.row_count,
          message: `Query executed. ${detail.execution.row_count} row(s) affected.`,
          error: !detail.execution.success,
        });
      }
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not load history item."));
    } finally {
      setLoading(false);
    }
  };

  const getRecommendedId = () => {
    if (!session?.recommendation) return null;
    const match = session.recommendation.match(/\d/);
    return match ? Number.parseInt(match[0], 10) : null;
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <span className="logo">QueryMind</span>
        <span className="tagline">Natural Language to SQL</span>
      </header>

      <aside className="sidebar">
        <div className="sidebar-tabs">
          {["history", "schema"].map((tab) => (
            <button
              key={tab}
              className={`sidebar-tab ${sidebarTab === tab ? "active" : ""}`}
              onClick={() => setSidebarTab(tab)}
              type="button"
            >
              {tab}
            </button>
          ))}
        </div>
        {sidebarTab === "history" ? (
          <HistoryList
            activeSessionId={session?.session_id}
            refreshKey={historyRefresh}
            onSelect={handleHistorySelect}
          />
        ) : (
          <SchemaBrowser />
        )}
      </aside>

      <main className="main-panel">
        <section className="query-section">
          <QueryInput onSubmit={handleGenerate} loading={loading} />
        </section>

        <section className="results-section">
          {loading && (
            <div className="loading-dots">
              <div className="dot" />
              <div className="dot" />
              <div className="dot" />
              <span>Analysing schema and generating queries...</span>
            </div>
          )}

          {error && <div className="validation-error page-error">{error}</div>}

          {session && !loading && (
            <>
              <div className="section-label">
                {session.alternatives?.length || 0} alternatives generated
                {session.assumptions && (
                  <span className="assumption-text">
                    Assumption: {session.assumptions}
                  </span>
                )}
              </div>

              <div className="alt-cards-wrapper">
                {(session.alternatives || []).map((alt) => (
                  <AlternativeCard
                    key={alt.id}
                    alt={alt}
                    sessionId={session.session_id}
                    isDml={session.is_dml}
                    isRecommended={alt.id === getRecommendedId()}
                    question={session.question}
                    onResult={(value) => {
                      setResult(value);
                      setHistoryRefresh((current) => current + 1);
                    }}
                  />
                ))}
              </div>

              {result && (
                <>
                  <div className="section-label">Execution Result</div>
                  <ResultTable result={result} />
                </>
              )}
            </>
          )}

          {!session && !loading && !error && (
            <div className="empty-state">
              <div className="icon">SQL</div>
              <p>Ask a question in plain English.</p>
              <p>Try: "Show the top 5 customers by total purchases"</p>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
