import { useState } from "react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import ImpactBadge from "./ImpactBadge";
import CorrectionCard from "./CorrectionCard";
import { correctQuery, estimateImpact, executeQuery } from "../api/client";

const RISK_ICON = { safe: "OK", caution: "!", danger: "X" };

const getCteNames = (sql) => {
  const names = new Set();
  const ctePattern = /(?:with|,)\s+("?[\w]+"?)\s+as\s*\(/gi;
  let match = ctePattern.exec(sql);

  while (match) {
    names.add(match[1].replaceAll('"', "").toLowerCase());
    match = ctePattern.exec(sql);
  }

  return names;
};

const isMissingCteError = (message, cteNames) => {
  const match = message.match(/Table '([^']+)' does not exist/i);
  return match && cteNames.has(match[1].replaceAll('"', "").toLowerCase());
};

const codeStyle = {
  ...oneDark,
  'pre[class*="language-"]': {
    ...oneDark['pre[class*="language-"]'],
    background: "#0D1117",
    margin: 0,
    padding: "14px",
  },
  'code[class*="language-"]': {
    ...oneDark['code[class*="language-"]'],
    background: "#0D1117",
    fontFamily: "var(--font-code)",
    fontSize: "13px",
  },
};

export default function AlternativeCard({
  alt,
  sessionId,
  isDml,
  isRecommended,
  question,
  onResult,
}) {
  const [impact, setImpact] = useState(null);
  const [loadingImpact, setLoadingImpact] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [correction, setCorrection] = useState(null);
  const [correcting, setCorrecting] = useState(false);

  const risk = alt.risk_level || "safe";
  const cteNames = getCteNames(alt.sql || "");
  const validationErrors = (alt.validation?.errors || []).filter(
    (item) => !isMissingCteError(item, cteNames),
  );
  const validationWarnings = alt.validation?.warnings || [];
  const hasValidationIssues =
    validationErrors.length > 0 || validationWarnings.length > 0;

  const handleImpact = async () => {
    setLoadingImpact(true);
    try {
      const response = await estimateImpact(alt.sql, isDml);
      setImpact(response.data);
    } catch (error) {
      setImpact({
        error: error.response?.data?.detail || "Failed to estimate impact",
      });
    } finally {
      setLoadingImpact(false);
    }
  };

  const handleExecute = async (confirmed = false) => {
    setExecuting(true);
    setShowConfirm(false);
    setCorrection(null);
    try {
      const response = await executeQuery(alt.sql, isDml, confirmed, sessionId);
      onResult(response.data);
    } catch (error) {
      const detail = error.response?.data?.detail;
      const errorMessage =
        typeof detail === "string"
          ? detail
          : detail?.errors?.join("; ") || detail?.message || "Execution failed";
      setCorrecting(true);
      try {
        const response = await correctQuery(
          question,
          alt.sql,
          errorMessage,
          sessionId,
        );
        setCorrection(response.data);
        onResult({
          error: true,
          message: errorMessage,
          errors: typeof detail === "object" ? detail.errors : [],
        });
      } catch {
        onResult({ error: true, message: errorMessage });
      } finally {
        setCorrecting(false);
      }
    } finally {
      setExecuting(false);
    }
  };

  const onClickExecute = () => {
    if (isDml) setShowConfirm(true);
    else handleExecute(false);
  };

  return (
    <article className={`alt-card ${isRecommended ? "recommended" : ""}`}>
      <div className="alt-card-header">
        <div className="alt-title-row">
          <span className="alt-label">
            Option {alt.id} - {alt.label}
          </span>
          {isRecommended && <span className="recommended-tag">Recommended</span>}
        </div>
        <span className={`risk-badge ${risk}`}>
          {RISK_ICON[risk] || "OK"} {risk}
        </span>
      </div>

      <div className="alt-card-body">
        <div className="code-block">
          <SyntaxHighlighter language="sql" style={codeStyle}>
            {alt.sql}
          </SyntaxHighlighter>
        </div>

        <p className="explanation">{alt.explanation}</p>

        <div className="alt-meta">
          <div className="meta-pill">
            Tables: <span>{(alt.tables_used || []).join(", ") || "-"}</span>
          </div>
          <div className="meta-pill">
            Impact: <span>{alt.estimated_impact || "-"}</span>
          </div>
          {alt.risk_reason && (
            <div className="meta-pill caution-text">{alt.risk_reason}</div>
          )}
        </div>

        {hasValidationIssues && (
          <div className="validation-issues">
            {validationErrors.map((item) => (
              <div key={item} className="validation-error">
                {item}
              </div>
            ))}
            {validationWarnings.map((item) => (
              <div key={item} className="validation-warning">
                {item}
              </div>
            ))}
          </div>
        )}

        <ImpactBadge impact={impact} />

        {showConfirm && (
          <div className="confirm-banner">
            <span>This is a write operation. Execute anyway?</span>
            <div className="confirm-actions">
              <button
                className="btn-impact"
                onClick={() => setShowConfirm(false)}
                type="button"
              >
                Cancel
              </button>
              <button
                className="btn-confirm-execute"
                onClick={() => handleExecute(true)}
                type="button"
              >
                Yes, Execute
              </button>
            </div>
          </div>
        )}

        {correcting && (
          <div className="loading-dots correction-loading">
            <div className="dot" />
            <div className="dot" />
            <div className="dot" />
            <span>Query failed. Asking Claude to fix it...</span>
          </div>
        )}

        {correction && (
          <CorrectionCard
            correction={correction}
            sessionId={sessionId}
            isDml={isDml}
            onResult={onResult}
          />
        )}
      </div>

      <div className="alt-card-actions">
        <button
          className="btn-impact"
          onClick={handleImpact}
          disabled={loadingImpact}
          type="button"
        >
          {loadingImpact ? "Estimating..." : "Estimate Impact"}
        </button>
        <button
          className={`btn-execute ${
            isDml ? (risk === "danger" ? "danger-dml" : "dml") : ""
          }`}
          onClick={onClickExecute}
          disabled={executing || correcting}
          type="button"
        >
          {executing ? "Running..." : isDml ? "Execute Write" : "Run Query"}
        </button>
      </div>
    </article>
  );
}
