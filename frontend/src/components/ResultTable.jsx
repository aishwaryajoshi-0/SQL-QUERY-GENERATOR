import { exportToCSV } from "../api/client";

export default function ResultTable({ result }) {
  if (!result) return null;

  if (result.error) {
    return (
      <div className="result-error">
        <div className="validation-error">
          {result.message || "Execution failed"}
        </div>
        {(result.errors || []).map((item) => (
          <div key={item} className="validation-error">
            {item}
          </div>
        ))}
      </div>
    );
  }

  if (result.type !== "SELECT") {
    return (
      <div className="impact-line success-line">
        {result.message} ({result.rows_affected} row
        {result.rows_affected !== 1 ? "s" : ""} affected)
      </div>
    );
  }

  return (
    <div className="result-output">
      <div className="result-meta">
        <span className="count">{result.row_count}</span>
        <span>rows returned</span>
        <span className="separator">|</span>
        <span>{result.columns?.length || 0} columns</span>
        {result.rows?.length > 0 && (
          <button
            className="btn-export"
            onClick={() => exportToCSV(result.columns, result.rows)}
            type="button"
          >
            Export CSV
          </button>
        )}
      </div>
      <div className="result-table-wrapper">
        <table className="result-table">
          <thead>
            <tr>
              {(result.columns || []).map((column) => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(result.rows || []).map((row, index) => (
              <tr key={`${index}-${JSON.stringify(row)}`}>
                {(result.columns || []).map((column) => (
                  <td key={column}>
                    {row[column] === null ? (
                      <span className="null-value">NULL</span>
                    ) : (
                      String(row[column])
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
