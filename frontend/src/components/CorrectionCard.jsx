import { useState } from "react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { executeQuery } from "../api/client";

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

export default function CorrectionCard({
  correction,
  sessionId,
  isDml,
  onResult,
}) {
  const [executing, setExecuting] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const isValid = correction.validation?.is_valid;

  const handleExecute = async (confirmed = false) => {
    setExecuting(true);
    setShowConfirm(false);
    try {
      const response = await executeQuery(
        correction.corrected_sql,
        isDml,
        confirmed,
        sessionId,
      );
      onResult(response.data);
    } catch (error) {
      const detail = error.response?.data?.detail;
      onResult({
        error: true,
        message: typeof detail === "string" ? detail : detail?.message,
        errors: typeof detail === "object" ? detail.errors : [],
      });
    } finally {
      setExecuting(false);
    }
  };

  return (
    <article className="correction-card">
      <div className="correction-header">
        <div className="correction-title-row">
          <span className="correction-title">Auto-corrected Query</span>
          <span className="confidence-tag">
            {correction.confidence} confidence
          </span>
        </div>
        {isValid ? (
          <span className="validation-pass">Validation passed</span>
        ) : (
          <span className="validation-fail">Validation failed</span>
        )}
      </div>

      <div className="correction-body">
        <div className="root-cause">
          <strong>Root cause:</strong> {correction.root_cause}
        </div>
        <div className="fix-applied">
          <strong>Fix applied:</strong> {correction.what_changed}
        </div>

        <div className="code-block">
          <SyntaxHighlighter language="sql" style={codeStyle}>
            {correction.corrected_sql}
          </SyntaxHighlighter>
        </div>

        {(correction.validation?.warnings || []).map((item) => (
          <div key={item} className="validation-warning">
            {item}
          </div>
        ))}
        {(correction.validation?.errors || []).map((item) => (
          <div key={item} className="validation-error">
            {item}
          </div>
        ))}

        {showConfirm && (
          <div className="confirm-banner">
            <span>This is a write operation. Execute the corrected query?</span>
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
      </div>

      <div className="alt-card-actions">
        <button
          className={`btn-execute ${isDml ? "dml" : ""}`}
          onClick={() => (isDml ? setShowConfirm(true) : handleExecute(false))}
          disabled={executing || !isValid}
          type="button"
        >
          {executing
            ? "Running..."
            : isDml
              ? "Execute Corrected Write"
              : "Run Corrected Query"}
        </button>
      </div>
    </article>
  );
}
