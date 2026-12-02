
import { useState } from "react";
import {
  Database,
  FileText,
  ChevronDown,
  Code,
  Layers,
  Copy,
  Check
} from "lucide-react";

function EvidencePanel({ result }) {
  const [showSQL, setShowSQL] = useState(false);
  const [showDocuments, setShowDocuments] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!result) return null;

  const { route, sql, documents = [] } = result;

  const copySQL = async () => {
    if (!sql?.query) return;

    try {
      await navigator.clipboard.writeText(sql.query);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch (error) {
      console.error("Could not copy SQL:", error);
    }
  };

  const formatValue = (value) => {
    if (value === null || value === undefined) {
      return <span className="text-gray-500 italic">NULL</span>;
    }

    if (typeof value === "boolean") {
      return value ? "True" : "False";
    }

    if (typeof value === "object") {
      return JSON.stringify(value);
    }

    return String(value);
  };

  return (
    <div className="mt-4 border border-gray-700 rounded-xl overflow-hidden">

      {/* Retrieval route */}
      <div className="p-4 bg-gray-900 flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm">
          <Layers size={17} className="text-blue-400" />
          <span className="text-gray-300">Retrieval Strategy</span>
        </div>

        <span className="px-3 py-1 rounded-full text-xs bg-blue-500/20 text-blue-300">
          {route}
        </span>
      </div>

      {/* SQL Evidence */}
      {sql && (
        <div className="border-t border-gray-700">
          <button
            onClick={() => setShowSQL(!showSQL)}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-800/60"
          >
            <div className="flex items-center gap-2 text-sm">
              <Database size={17} className="text-green-400" />
              <span>SQL Evidence</span>
              <span className="text-xs text-gray-500">
                ({sql.row_count} records)
              </span>
            </div>

            <ChevronDown
              size={18}
              className={`transition-transform ${
                showSQL ? "rotate-180" : ""
              }`}
            />
          </button>

          {showSQL && (
            <div className="p-4 bg-gray-950">

              {/* Generated SQL */}
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-xs text-gray-400">
                  <Code size={14} />
                  Generated SQL
                </div>

                <button
                  onClick={copySQL}
                  className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-white"
                >
                  {copied ? <Check size={14} /> : <Copy size={14} />}
                  {copied ? "Copied" : "Copy SQL"}
                </button>
              </div>

              <pre className="text-xs text-green-300 whitespace-pre-wrap overflow-x-auto bg-gray-900 p-3 rounded-lg border border-gray-800">
                {sql.query}
              </pre>

              {/* Result summary */}
              <div className="flex flex-wrap items-center justify-between gap-2 mt-4 mb-3">
                <span className="text-xs text-gray-400">
                  Query Results
                </span>

                <span className="text-xs text-green-400">
                  {sql.row_count} records found
                </span>
              </div>

              {/* Results table */}
              {Array.isArray(sql.records) && sql.records.length > 0 ? (
                <div className="overflow-x-auto rounded-lg border border-gray-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-gray-800 text-gray-300">
                      <tr>
                        {Object.keys(sql.records[0]).map((column) => (
                          <th
                            key={column}
                            className="px-4 py-3 font-semibold whitespace-nowrap"
                          >
                            {column}
                          </th>
                        ))}
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-gray-800">
                      {sql.records.map((record, index) => (
                        <tr
                          key={index}
                          className="hover:bg-gray-800/50"
                        >
                          {Object.keys(sql.records[0]).map((column) => (
                            <td
                              key={column}
                              className="px-4 py-3 text-gray-300 whitespace-nowrap max-w-xs"
                            >
                              <div className="truncate" title={String(record[column] ?? "NULL")}>
                                {formatValue(record[column])}
                              </div>
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-center py-6 text-sm text-gray-500">
                  No matching records found.
                </div>
              )}

              {sql.truncated && (
                <p className="mt-3 text-xs text-yellow-400">
                  Results were truncated. Only the available records are displayed.
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {/* Document Evidence */}
      {documents.length > 0 && (
        <div className="border-t border-gray-700">
          <button
            onClick={() => setShowDocuments(!showDocuments)}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-800/60"
          >
            <div className="flex items-center gap-2 text-sm">
              <FileText size={17} className="text-purple-400" />
              <span>Document Sources</span>
              <span className="text-xs text-gray-500">
                ({documents.length})
              </span>
            </div>

            <ChevronDown
              size={18}
              className={`transition-transform ${
                showDocuments ? "rotate-180" : ""
              }`}
            />
          </button>

          {showDocuments && (
            <div className="p-4 space-y-3 bg-gray-950">
              {documents.map((doc, index) => (
                <div
                  key={`${doc.citation}-${index}`}
                  className="p-3 rounded-lg bg-gray-800 border border-gray-700"
                >
                  <p className="text-sm text-purple-300 font-medium mb-2">
                    {doc.citation}
                  </p>

                  <p className="text-xs text-gray-300 whitespace-pre-wrap">
                    {doc.text}
                  </p>

                  <p className="text-xs text-gray-500 mt-2">
                    Distance: {Number(doc.distance).toFixed(4)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default EvidencePanel;
