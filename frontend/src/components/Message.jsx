
import { useState } from "react";
import {
  User,
  BrainCircuit,
  FileText,
  X,
  ExternalLink
} from "lucide-react";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import EvidencePanel from "./EvidencePanel";

function Message({ message }) {
  const isUser = message.role === "user";
  const [selectedCitation, setSelectedCitation] = useState(null);

  const documents = Array.isArray(message.result?.documents)
    ? message.result.documents.filter(
        (doc) => doc && typeof doc === "object"
      )
    : [];

  const normalizeCitation = (citation) => {
    if (typeof citation !== "string") return "";

    return citation
      .replace(/^\[DOC:\s*/i, "")
      .replace(/\]$/, "")
      .trim();
  };

  const selectedDocument = documents.find(
    (doc) =>
      normalizeCitation(doc.citation) ===
      normalizeCitation(selectedCitation)
  );

  const getPdfUrl = (citation) => {
    const normalized = normalizeCitation(citation);
    const match = normalized.match(/^(.*?)#p(\d+)$/);

    if (!match) return null;

    const [, filename, page] = match;

    return `http://127.0.0.1:8000/api/documents/${encodeURIComponent(
      filename
    )}#page=${page}`;
  };

  const openPdf = (citation) => {
    const url = getPdfUrl(citation);

    if (!url) {
      console.error("Invalid document citation:", citation);
      return;
    }

    window.open(url, "_blank", "noopener,noreferrer");
  };

  const formattedContent = isUser
    ? message.content
    : (message.content || "").replace(
        /\[DOC:\s*([^\]]+)\]/g,
        (_, citation) =>
          `[${citation}](#citation-${encodeURIComponent(
            citation.trim()
          )})`
      );

  return (
    <div
      className={`flex gap-4 mb-6 ${
        isUser ? "justify-end" : "justify-start"
      }`}
    >
      {!isUser && (
        <div className="w-9 h-9 rounded-full bg-blue-600 flex items-center justify-center shrink-0">
          <BrainCircuit size={20} />
        </div>
      )}

      <div
        className={`max-w-[85%] min-w-0 rounded-2xl px-5 py-4 ${
          isUser
            ? "bg-blue-600 text-white"
            : "bg-gray-800 text-gray-100"
        }`}
      >
        {/* Message header */}
        <div className="flex items-center gap-2 mb-3 text-xs opacity-70">
          {isUser ? <User size={14} /> : <BrainCircuit size={14} />}
          {isUser ? "You" : "RagQuest"}
        </div>

        {/* Markdown content */}
        <div className="
          space-y-3 leading-7
          [&_h1]:text-xl [&_h1]:font-bold
          [&_h2]:text-lg [&_h2]:font-semibold
          [&_h3]:font-semibold
          [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:space-y-1
          [&_ol]:list-decimal [&_ol]:pl-6 [&_ol]:space-y-1
          [&_strong]:font-semibold [&_strong]:text-white
          [&_code]:bg-gray-950 [&_code]:px-1 [&_code]:rounded
          [&_pre]:bg-gray-950 [&_pre]:p-4 [&_pre]:rounded-lg
          [&_pre]:overflow-x-auto
          [&_table]:w-full [&_table]:text-sm
          [&_th]:bg-gray-900 [&_th]:p-2 [&_th]:text-left
          [&_td]:p-2 [&_td]:border-t [&_td]:border-gray-700
        ">
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              a: ({ href, children }) => {
                if (href?.startsWith("#citation-")) {
                  const citation = decodeURIComponent(
                    href.substring("#citation-".length)
                  );

                  return (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedCitation(citation);
                        openPdf(citation);
                      }}
                      className="inline text-blue-400 underline underline-offset-2 hover:text-blue-300 cursor-pointer"
                    >
                      {children}
                    </button>
                  );
                }

                return (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-400 underline"
                  >
                    {children}
                  </a>
                );
              }
            }}
          >
            {formattedContent}
          </ReactMarkdown>
        </div>

        {/* Selected document preview */}
        {selectedCitation && (
          <div className="mt-4 p-4 rounded-xl bg-gray-950 border border-blue-500/40">

            <div className="flex items-center justify-between gap-3 mb-3">
              <div className="flex items-center gap-2 text-blue-300 text-sm font-medium">
                <FileText size={17} />
                Source document
              </div>

              <button
                onClick={() => setSelectedCitation(null)}
                className="text-gray-400 hover:text-white"
                aria-label="Close source"
              >
                <X size={18} />
              </button>
            </div>

            <p className="text-sm text-purple-300 mb-3 break-all">
              {normalizeCitation(selectedCitation)}
            </p>

            {selectedDocument ? (
              <div className="max-h-72 overflow-y-auto">
                <p className="text-sm text-gray-300 whitespace-pre-wrap leading-6">
                  {selectedDocument.text}
                </p>
              </div>
            ) : (
              <p className="text-sm text-yellow-400">
                This citation was not included in the retrieved document evidence for this answer.
              </p>
            )}

            <button
              onClick={() => openPdf(selectedCitation)}
              className="mt-4 flex items-center gap-2 text-sm text-blue-400 hover:text-blue-300"
            >
              <ExternalLink size={15} />
              Open original PDF
            </button>
          </div>
        )}

        {/* Evidence panel */}
        {!isUser && message.result && (
          <EvidencePanel result={message.result} />
        )}
      </div>

      {isUser && (
        <div className="w-9 h-9 rounded-full bg-gray-700 flex items-center justify-center shrink-0">
          <User size={20} />
        </div>
      )}
    </div>
  );
}

export default Message;
