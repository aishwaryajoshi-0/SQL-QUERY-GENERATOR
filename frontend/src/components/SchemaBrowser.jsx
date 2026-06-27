import { useEffect, useState } from "react";
import { fetchSchema } from "../api/client";

export default function SchemaBrowser() {
  const [schema, setSchema] = useState(null);
  const [expanded, setExpanded] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSchema()
      .then((response) => setSchema(response.data))
      .catch(() => setSchema(null))
      .finally(() => setLoading(false));
  }, []);

  const toggle = (table) => {
    setExpanded((current) => ({ ...current, [table]: !current[table] }));
  };

  if (loading) {
    return <div className="schema-state">Loading schema...</div>;
  }

  if (!schema) {
    return <div className="schema-state error">Could not load schema.</div>;
  }

  return (
    <div className="schema-browser">
      {Object.entries(schema).map(([table, meta]) => (
        <div key={table} className="schema-table">
          <button
            className="schema-table-row"
            onClick={() => toggle(table)}
            type="button"
          >
            <span className="schema-table-name">
              <span className="schema-chevron">
                {expanded[table] ? "v" : ">"}
              </span>
              {table}
            </span>
            <span className="schema-row-count">{meta.row_count} rows</span>
          </button>

          {expanded[table] && (
            <div className="schema-details">
              {meta.foreign_keys?.length > 0 && (
                <div className="schema-fks">
                  {meta.foreign_keys.map((fk) => (
                    <div
                      key={`${fk.from_column}-${fk.to_table}-${fk.to_column}`}
                      className="schema-fk"
                    >
                      FK {fk.from_column} -&gt; {fk.to_table}.{fk.to_column}
                    </div>
                  ))}
                </div>
              )}

              {meta.columns.map((column) => {
                const isPK = meta.primary_keys?.includes(column.name);
                const isFK = meta.foreign_keys?.some(
                  (fk) => fk.from_column === column.name,
                );

                return (
                  <div key={column.name} className="schema-column">
                    <span className="schema-column-name">
                      <span
                        className={`schema-key-marker ${
                          isPK ? "pk" : isFK ? "fk" : ""
                        }`}
                        title={isPK ? "Primary key" : isFK ? "Foreign key" : ""}
                      >
                        {isPK ? "PK" : isFK ? "FK" : ""}
                      </span>
                      <span className={isPK ? "schema-primary-name" : ""}>
                        {column.name}
                      </span>
                    </span>
                    <span className="schema-column-type">
                      {column.type.split("(")[0].toLowerCase()}
                      {column.nullable === false && (
                        <span className="schema-required">*</span>
                      )}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
