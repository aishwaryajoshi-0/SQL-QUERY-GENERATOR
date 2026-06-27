import axios from "axios";

const API_HOST =
  import.meta.env.VITE_API_HOST ||
  `${window.location.protocol}//${window.location.hostname}:8000`;

const api = axios.create({
  baseURL: API_HOST,
});

export const getApiErrorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail;

  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  if (detail?.errors?.length) return detail.errors.join("; ");
  if (detail?.message) return detail.message;
  if (error.code === "ERR_NETWORK" || !error.response) {
    return `Cannot reach backend at ${API_HOST}. Start the backend server and try again.`;
  }

  return fallback;
};

export const generateQuery = (question) =>
  api.post("/query/generate", { question });

export const executeQuery = (sql, is_dml, confirmed, session_id) =>
  api.post("/query/execute", { sql, is_dml, confirmed, session_id });

export const estimateImpact = (sql, is_dml) =>
  api.post("/query/impact", { sql, is_dml });

export const fetchHistory = (limit = 20) =>
  api.get(`/query/history?limit=${limit}`);

export const fetchSessionDetail = (session_id) =>
  api.get(`/query/history/${session_id}`);

export const fetchSchema = () =>
  api.get("/schema/raw");

export const correctQuery = (
  original_question,
  failed_sql,
  error_message,
  session_id,
) =>
  api.post("/query/correct", {
    original_question,
    failed_sql,
    error_message,
    session_id,
  });

export const exportToCSV = (
  columns,
  rows,
  filename = "querymind_result",
) => {
  const escapeCell = (value) => {
    if (value === null || value === undefined) return "";
    const text = String(value);
    return text.includes(",") || text.includes('"') || text.includes("\n")
      ? `"${text.replace(/"/g, '""')}"`
      : text;
  };

  const header = columns.map(escapeCell).join(",");
  const body = rows.map((row) =>
    columns.map((column) => escapeCell(row[column])).join(","),
  );
  const csv = [header, ...body].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${filename}_${Date.now()}.csv`;
  link.click();
  URL.revokeObjectURL(url);
};
