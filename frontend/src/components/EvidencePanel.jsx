
import { useState } from "react";
import {
  Database,
  FileText,
  ChevronDown,
  Code,
  Layers
} from "lucide-react";

function EvidencePanel({ result }) {
  const [showSQL, setShowSQL] = useState(false);
  const [showDocuments, setShowDocuments] = useState(false);

  if (!result) return null;

  const { route, sql, documents = [] } = result;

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
              className={`transition-transform ${showSQL ? "rotate-180" : ""}`}
            />
          </button>

          {showSQL && (
            <div className="p-4 bg-gray-950">
              <div className="flex items-center gap-2 mb-3 text-xs text-gray-400">
                <Code size={14} />
                Generated SQL
              </div>

              <pre className="text-xs text-green-300 whitespace-pre-wrap overflow-x-auto">
                {sql.query}
              </pre>

              <div className="mt-4 text-xs text-gray-400">
                Matching records: {sql.row_count}
              </div>

              <details className="mt-3">
                <summary className="text-sm text-blue-400 cursor-pointer">
                  View database records
                </summary>

                <pre className="mt-3 text-xs text-gray-300 whitespace-pre-wrap overflow-x-auto">
                  {JSON.stringify(sql.records, null, 2)}
                </pre>
              </details>

              {sql.truncated && (
                <p className="mt-3 text-xs text-yellow-400">
                  Results were truncated.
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
              className={`transition-transform ${showDocuments ? "rotate-180" : ""}`}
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
