import { useEffect, useState } from "react";
import {
  X,
  ExternalLink,
  Mail,
  MessageSquare,
  FileText,
  Terminal,
  Database,
  Paperclip,
  LoaderCircle,
} from "lucide-react";
import { fetchSourceDetail, getPdfViewerUrl } from "../api";

const TYPE_META = {
  pdf: { label: "PDF Document", Icon: FileText, color: "text-blue-400" },
  document: { label: "Document", Icon: FileText, color: "text-indigo-400" },
  email: { label: "Email", Icon: Mail, color: "text-amber-400" },
  email_attachment: { label: "Email Attachment", Icon: Paperclip, color: "text-orange-400" },
  slack: { label: "Slack Message", Icon: MessageSquare, color: "text-pink-400" },
  log: { label: "System Log", Icon: Terminal, color: "text-emerald-400" },
  sql: { label: "SQL Database Record", Icon: Database, color: "text-green-400" },
};

function SourceDetailModal({ target, onClose }) {
  const [state, setState] = useState({
    key: null,
    detail: null,
    error: null,
  });

  const targetKey = target ? `${target.sourceType}:${target.sourceId}` : null;

  useEffect(() => {
    if (!target) return;
    let cancelled = false;

    fetchSourceDetail(target.sourceType, target.sourceId, target.metadata)
      .then((data) => {
        if (!cancelled) {
          setState({ key: targetKey, detail: data, error: null });
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setState({ key: targetKey, detail: null, error: err.message });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [target, targetKey]);

  if (!target) return null;

  const loading = state.key !== targetKey;
  const detail = loading ? null : state.detail;
  const error = loading ? null : state.error;

  const typeInfo = TYPE_META[target.sourceType] || TYPE_META.document;
  const Icon = typeInfo.Icon;
  const pdfFilename =
    target.sourceType === "pdf"
      ? target.metadata?.source_file || target.sourceId.split("#")[0]
      : null;
  const pdfPage = target.metadata?.page_number;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl max-h-[85vh] flex flex-col bg-[#0F172A] border border-gray-700 rounded-2xl shadow-2xl overflow-hidden text-gray-100"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 bg-gray-900 border-b border-gray-800 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <Icon size={18} className={typeInfo.color} />
            <span className="font-semibold text-sm">{typeInfo.label}</span>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-gray-800 text-purple-300 truncate">
              {target.citation || target.sourceId}
            </span>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {pdfFilename && (
              <a
                href={getPdfViewerUrl(pdfFilename, pdfPage)}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300 px-3 py-1.5 rounded-lg bg-blue-500/10 border border-blue-500/30"
              >
                <ExternalLink size={13} />
                Open PDF{pdfPage ? ` (p. ${pdfPage})` : ""}
              </a>
            )}
            <button
              type="button"
              onClick={onClose}
              className="text-gray-400 hover:text-white p-1"
              aria-label="Close source detail"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="p-5 overflow-y-auto space-y-4">
          {loading && (
            <div className="flex items-center gap-2 text-sm text-gray-400 py-8 justify-center">
              <LoaderCircle size={18} className="animate-spin text-blue-400" />
              Loading stored source record...
            </div>
          )}

          {error && (
            <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300">
              Could not load live source detail: {error}
            </div>
          )}

          {detail?.metadata && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs bg-gray-900/70 p-3 rounded-xl border border-gray-800">
              {Object.entries(detail.metadata).map(([k, v]) => {
                if (
                  v === null ||
                  v === undefined ||
                  v === "" ||
                  (Array.isArray(v) && v.length === 0)
                ) {
                  return null;
                }
                return (
                  <div key={k} className="flex gap-2 min-w-0">
                    <span className="text-gray-500 shrink-0">{k}:</span>
                    <span className="text-gray-200 break-all">
                      {Array.isArray(v) ? v.join(", ") : String(v)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}

          {detail?.context && Array.isArray(detail.context) ? (
            <div className="rounded-xl border border-gray-800 bg-gray-950 overflow-hidden">
              <div className="px-3 py-2 text-[11px] text-gray-400 bg-gray-900 border-b border-gray-800">
                Log File Context ({detail.filename})
              </div>
              <div className="divide-y divide-gray-900 font-mono text-xs">
                {detail.context.map((line) => (
                  <div
                    key={line.line_number}
                    className={`px-3 py-2 flex gap-3 ${
                      line.is_target
                        ? "bg-emerald-500/15 text-emerald-200"
                        : "text-gray-400"
                    }`}
                  >
                    <span className="text-gray-500 select-none w-12 shrink-0 text-right">
                      {line.line_number}
                    </span>
                    <span className="whitespace-pre-wrap break-all">
                      {line.text}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-gray-800 bg-gray-950 p-4">
              <pre className="text-xs text-gray-200 whitespace-pre-wrap leading-6 font-sans">
                {detail?.content || target.snippet || "No content available."}
              </pre>
            </div>
          )}

          {Array.isArray(detail?.thread) && detail.thread.length > 1 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide">
                Thread Context ({detail.thread.length} messages)
              </p>
              <div className="space-y-2">
                {detail.thread.map((item, idx) => (
                  <div
                    key={item.email_id || item.message_id || idx}
                    className="p-3 rounded-lg bg-gray-900 border border-gray-800 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between text-gray-400">
                      <span className="text-purple-300 font-medium">
                        {item.email_id || item.message_id} •{" "}
                        {item.sender || item.user_name}
                      </span>
                      <span>{item.timestamp_utc || item.timestamp}</span>
                    </div>
                    {item.subject && (
                      <p className="text-gray-200 font-medium">{item.subject}</p>
                    )}
                    {item.text && (
                      <p className="text-gray-300 whitespace-pre-wrap">
                        {item.text}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default SourceDetailModal;
