export default function ImpactBadge({ impact }) {
  if (!impact) return null;

  const text = impact.error
    ? `Error: ${impact.error}`
    : impact.estimated_rows_returned !== undefined
      ? `~ ${impact.estimated_rows_returned} rows will be returned`
      : `~ ${impact.estimated_rows_affected} rows will be affected`;

  return (
    <div className="impact-line">
      {text}
      {impact.warning ? ` - ${impact.warning}` : ""}
    </div>
  );
}
