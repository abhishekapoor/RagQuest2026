import { useState } from "react";
import {
  Database,
  FileText,
  Mail,
  Paperclip,
  MessageSquare,
  Terminal,
  ChevronDown,
  Code,
  Layers,
  Copy,
  Check,
  ExternalLink,
  Eye,
} from "lucide-react";
import { getPdfViewerUrl } from "../api";

const GROUP_CONFIG = [
  { key: "pdf", title: "PDF Documents", Icon: FileText, color: "text-blue-400" },
  { key: "document", title: "Documents", Icon: FileText, color: "text-indigo-400" },
  { key: "email", title: "Emails", Icon: Mail, color: "text-amber-400" },
  { key: "email_attachment", title: "Email Attachments", Icon: Paperclip, color: "text-orange-400" },
  { key: "slack", title: "Slack Messages", Icon: MessageSquare, color: "text-pink-400" },
  { key: "log", title: "System Logs", Icon: Terminal, color: "text-emerald-400" },
];

function SourceCard({ src, onInspectSource }) {
  const [expanded, setExpanded] = useState(false);
  const meta = src.metadata || {};
  const isPdf = src.source_type === "pdf";
  const pageNum = meta.page_number;

  return (
    <div className="p-3 rounded-lg bg-gray-900 border border-gray-800 space-y-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-purple-300">
              {src.citation || src.source_id}
            </span>
            {src.filename && (
              <span className="text-xs text-gray-400 truncate max-w-xs">
                {src.filename}
              </span>
            )}
            {pageNum != null && (
              <span className="text-[11px] px-2 py-0.5 rounded bg-blue-500/15 text-blue-300">
                Page {pageNum}
              </span>
            )}
          </div>

          {/* Source-specific metadata line */}
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-gray-400">
            {meta.subject && <span>Subject: {meta.subject}</span>}
            {meta.email_subject && <span>Email: {meta.email_subject}</span>}
            {meta.sender && <span>From: {meta.sender}</span>}
            {meta.channel_name && <span>Channel: {meta.channel_name}</span>}
            {meta.user_name && <span>User: {meta.user_name}</span>}
            {meta.message_id && <span>Msg: {meta.message_id}</span>}
            {meta.timestamp && <span>Time: {meta.timestamp}</span>}
            {(meta.event_type || meta.action) && (
              <span>Event: {meta.event_type || meta.action}</span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {typeof src.relevance_score === "number" && (
            <span className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300">
              Score {(src.relevance_score * 100).toFixed(0)}%
            </span>
          )}
          <button
            type="button"
            onClick={() =>
              onInspectSource?.({
                sourceType: src.source_type,
                sourceId: src.source_id,
                citation: src.citation,
                snippet: src.snippet,
                metadata: meta,
              })
            }
            className="flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-md bg-gray-800 hover:bg-gray-700 text-blue-300 transition"
          >
            <Eye size={12} />
            Details
          </button>
          {isPdf && src.filename && (
            <a
              href={getPdfViewerUrl(src.filename, pageNum)}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-md bg-blue-600/20 hover:bg-blue-600/35 text-blue-300 transition"
            >
              <ExternalLink size={12} />
              PDF
            </a>
          )}
        </div>
      </div>

      {/* Expandable snippet */}
      <div>
        <p
          className={`text-xs text-gray-300 whitespace-pre-wrap leading-5 ${
            expanded ? "" : "line-clamp-3"
          }`}
        >
          {src.snippet}
        </p>
        {src.snippet && src.snippet.length > 180 && (
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="mt-1 text-[11px] text-blue-400 hover:text-blue-300"
          >
            {expanded ? "Show less" : "Expand snippet"}
          </button>
        )}
      </div>
    </div>
  );
}

function EvidencePanel({ result, onInspectSource }) {
  const [openGroups, setOpenGroups] = useState({});
  const [showSQL, setShowSQL] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!result) return null;

  const { route, sql, sources_searched = [], timings } = result;

  // Support both new `sources` field and legacy `documents` field
  const rawSources = Array.isArray(result.sources)
    ? result.sources
    : Array.isArray(result.documents)
    ? result.documents.map((d) => ({
        source_type: String(d.citation || "").includes("#p") ? "pdf" : "document",
        source_id: d.citation || "",
        filename: "",
        citation: d.citation,
        snippet: d.text,
        relevance_score: null,
        distance: d.distance,
        metadata: {},
      }))
    : [];

  const grouped = {};
  for (const src of rawSources) {
    const key = src.source_type || "document";
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(src);
  }

  const totalSourceCount = rawSources.length + (sql?.row_count ? 1 : 0);

  const toggleGroup = (key) => {
    setOpenGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const activeGroupKeys = GROUP_CONFIG.map((g) => g.key).filter(
    (k) => grouped[k]?.length > 0
  );
  const allExpanded =
    activeGroupKeys.every((k) => openGroups[k]) && (!sql || showSQL);

  const handleToggleAll = () => {
    const next = !allExpanded;
    const nextGroups = {};
    for (const k of activeGroupKeys) nextGroups[k] = next;
    setOpenGroups(nextGroups);
    if (sql) setShowSQL(next);
  };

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
    if (typeof value === "boolean") return value ? "True" : "False";
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  };

  return (
    <div className="mt-4 border border-gray-700 rounded-xl overflow-hidden bg-gray-950/60">
      {/* Header summary */}
      <div className="p-3.5 bg-gray-900 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Layers size={16} className="text-blue-400" />
          <span className="text-gray-200 font-medium">Sources & Evidence</span>
          <span className="px-2 py-0.5 rounded-full bg-gray-800 text-gray-300">
            {totalSourceCount} {totalSourceCount === 1 ? "source" : "sources"}
          </span>
          {timings?.total_ms != null && (
            <span className="text-gray-500">
              ({Math.round(timings.total_ms)} ms)
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {sources_searched.map((s) => (
            <span
              key={s}
              className="px-2 py-0.5 rounded text-[10px] uppercase tracking-wider bg-gray-800 text-gray-400"
            >
              {s}
            </span>
          ))}
          {(activeGroupKeys.length > 0 || sql) && (
            <button
              type="button"
              onClick={handleToggleAll}
              className="px-2.5 py-0.5 rounded text-[11px] bg-gray-800 hover:bg-gray-700 text-blue-300 transition"
            >
              {allExpanded ? "Collapse all" : "Expand all"}
            </button>
          )}
          <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-500/20 text-blue-300">
            {route}
          </span>
        </div>
      </div>

      {/* Grouped unstructured source sections */}
      {GROUP_CONFIG.map(({ key, title, Icon, color }) => {
        const items = grouped[key];
        if (!items || items.length === 0) return null;
        const isOpen = !!openGroups[key];

        return (
          <div key={key} className="border-t border-gray-800">
            <button
              type="button"
              onClick={() => toggleGroup(key)}
              className="w-full px-4 py-3 flex items-center justify-between hover:bg-gray-800/50 transition text-left"
            >
              <div className="flex items-center gap-2 text-sm">
                <Icon size={16} className={color} />
                <span className="text-gray-200">{title}</span>
                <span className="text-xs text-gray-500">({items.length})</span>
              </div>
              <ChevronDown
                size={17}
                className={`text-gray-400 transition-transform ${
                  isOpen ? "rotate-180" : ""
                }`}
              />
            </button>

            {isOpen && (
              <div className="p-3 space-y-2.5 bg-gray-950">
                {items.map((src, idx) => (
                  <SourceCard
                    key={`${src.citation}-${src.source_id}-${idx}`}
                    src={src}
                    onInspectSource={onInspectSource}
                  />
                ))}
              </div>
            )}
          </div>
        );
      })}

      {/* SQL Database Records */}
      {sql && (
        <div className="border-t border-gray-800">
          <button
            type="button"
            onClick={() => setShowSQL(!showSQL)}
            className="w-full px-4 py-3 flex items-center justify-between hover:bg-gray-800/50 transition text-left"
          >
            <div className="flex items-center gap-2 text-sm">
              <Database size={16} className="text-green-400" />
              <span className="text-gray-200">SQL Database Records</span>
              <span className="text-xs text-gray-500">
                ({sql.row_count} {sql.row_count === 1 ? "row" : "rows"})
              </span>
            </div>
            <ChevronDown
              size={17}
              className={`text-gray-400 transition-transform ${
                showSQL ? "rotate-180" : ""
              }`}
            />
          </button>

          {showSQL && (
            <div className="p-4 bg-gray-950 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs text-gray-400">
                  <Code size={14} />
                  Executed SQL
                </div>
                <button
                  type="button"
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

              {Array.isArray(sql.records) && sql.records.length > 0 ? (
                <div className="overflow-x-auto rounded-lg border border-gray-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-gray-800 text-gray-300">
                      <tr>
                        {Object.keys(sql.records[0])
                          .filter((c) => c !== "_table")
                          .map((column) => (
                            <th
                              key={column}
                              className="px-3 py-2.5 font-semibold whitespace-nowrap"
                            >
                              {column}
                            </th>
                          ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800">
                      {sql.records.map((record, index) => {
                        const cols = Object.keys(sql.records[0]).filter(
                          (c) => c !== "_table"
                        );
                        return (
                          <tr key={index} className="hover:bg-gray-800/50">
                            {cols.map((column) => (
                              <td
                                key={column}
                                className="px-3 py-2.5 text-gray-300 whitespace-nowrap max-w-xs"
                              >
                                {column === "citation" &&
                                typeof record[column] === "string" ? (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      const ref = record[column]
                                        .replace(/^\[SQL:\s*/i, "")
                                        .replace(/\]$/, "")
                                        .trim();
                                      onInspectSource?.({
                                        sourceType: "sql",
                                        sourceId: ref,
                                        citation: record[column],
                                        snippet: JSON.stringify(record, null, 2),
                                        metadata: {},
                                      });
                                    }}
                                    className="text-green-400 underline hover:text-green-300"
                                  >
                                    {record[column]}
                                  </button>
                                ) : (
                                  <div
                                    className="truncate"
                                    title={String(record[column] ?? "NULL")}
                                  >
                                    {formatValue(record[column])}
                                  </div>
                                )}
                              </td>
                            ))}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-center py-4 text-xs text-gray-500">
                  No matching database records found.
                </div>
              )}

              {sql.truncated && (
                <p className="text-xs text-yellow-400">
                  Results were truncated at 500 rows.
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default EvidencePanel;
