import { useState } from "react";
import { User, BrainCircuit } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import EvidencePanel from "./EvidencePanel";
import SourceDetailModal from "./SourceDetailModal";

const CITATION_REGEX = /\[(DOC|PDF|EMAIL|SLACK|LOG|SQL):\s*([^\]]+)\]/g;

const CITATION_CHIP_STYLE = {
  DOC: "bg-blue-500/15 text-blue-300 border-blue-500/30 hover:bg-blue-500/25",
  PDF: "bg-blue-500/15 text-blue-300 border-blue-500/30 hover:bg-blue-500/25",
  EMAIL: "bg-amber-500/15 text-amber-300 border-amber-500/30 hover:bg-amber-500/25",
  SLACK: "bg-pink-500/15 text-pink-300 border-pink-500/30 hover:bg-pink-500/25",
  LOG: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/25",
  SQL: "bg-green-500/15 text-green-300 border-green-500/30 hover:bg-green-500/25",
};

function parseCitationTarget(prefix, body, sources = []) {
  const kind = prefix.toUpperCase();
  const cleanBody = body.trim();
  const fullCitation = `[${kind}: ${cleanBody}]`;

  const matched = sources.find(
    (s) =>
      s.citation?.toLowerCase() === fullCitation.toLowerCase() ||
      s.source_id?.toLowerCase() === cleanBody.toLowerCase()
  );

  if (matched) {
    return {
      sourceType: matched.source_type,
      sourceId: matched.source_id,
      citation: matched.citation,
      snippet: matched.snippet,
      metadata: matched.metadata || {},
    };
  }

  if (kind === "DOC" || kind === "PDF") {
    const pdfMatch = cleanBody.match(/^(.*?)(?:#p|,\s*p\.\s*)(\d+)$/i);
    if (pdfMatch) {
      const [, filename, page] = pdfMatch;
      return {
        sourceType: "pdf",
        sourceId: `${filename.trim()}#p${page}`,
        citation: fullCitation,
        metadata: { source_file: filename.trim(), page_number: Number(page) },
      };
    }
    const secMatch = cleanBody.match(/^(.*?)#(section_\d+)$/i);
    if (secMatch) {
      return {
        sourceType: "document",
        sourceId: cleanBody,
        citation: fullCitation,
        metadata: { source_file: secMatch[1].trim(), section: secMatch[2] },
      };
    }
    return {
      sourceType: cleanBody.toLowerCase().endsWith(".pdf") ? "pdf" : "document",
      sourceId: cleanBody,
      citation: fullCitation,
      metadata: { source_file: cleanBody },
    };
  }

  if (kind === "EMAIL") {
    return {
      sourceType: "email",
      sourceId: cleanBody,
      citation: fullCitation,
      metadata: {},
    };
  }
  if (kind === "SLACK") {
    return {
      sourceType: "slack",
      sourceId: cleanBody,
      citation: fullCitation,
      metadata: {},
    };
  }
  if (kind === "LOG") {
    return {
      sourceType: "log",
      sourceId: cleanBody,
      citation: fullCitation,
      metadata: {},
    };
  }
  return {
    sourceType: "sql",
    sourceId: cleanBody,
    citation: fullCitation,
    metadata: {},
  };
}

function Message({ message }) {
  const isUser = message.role === "user";
  const [inspectTarget, setInspectTarget] = useState(null);

  const sources = Array.isArray(message.result?.sources)
    ? message.result.sources
    : [];
  const route = message.result?.route;

  const formattedContent = isUser
    ? message.content
    : (message.content || "").replace(
        CITATION_REGEX,
        (full, prefix, body) => {
          const payload = encodeURIComponent(
            JSON.stringify({ prefix, body })
          );
          return `[${prefix}: ${body.trim()}](#citation-${payload})`;
        }
      );

  return (
    <div className={`flex gap-4 mb-6 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser && (
        <div className="w-9 h-9 rounded-full bg-blue-600/90 border border-blue-400/30 flex items-center justify-center shrink-0 shadow-sm">
          <BrainCircuit size={19} />
        </div>
      )}

      <div
        className={`max-w-[88%] min-w-0 rounded-2xl px-5 py-4 shadow-md ${
          isUser
            ? "bg-blue-600 text-white"
            : "bg-gray-800/90 border border-gray-700/70 text-gray-100"
        }`}
      >
        <div className="flex items-center justify-between gap-3 mb-3 text-xs">
          <div className="flex items-center gap-2 opacity-75">
            {isUser ? <User size={14} /> : <BrainCircuit size={14} />}
            <span className="font-medium">{isUser ? "You" : "RagQuest"}</span>
          </div>
          {!isUser && route && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold tracking-wide bg-blue-500/15 text-blue-300 border border-blue-500/25">
              {route}
            </span>
          )}
        </div>

        <div
          className="
            space-y-3 text-[14.5px] leading-7
            [&_h1]:text-xl [&_h1]:font-bold [&_h1]:text-white [&_h1]:pt-2
            [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-white [&_h2]:pt-2
            [&_h3]:text-[15px] [&_h3]:font-semibold [&_h3]:text-blue-200 [&_h3]:pt-3 [&_h3]:pb-1 [&_h3]:border-b [&_h3]:border-gray-700/60
            [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1.5
            [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-1.5
            [&_li]:text-gray-200
            [&_strong]:font-semibold [&_strong]:text-white
            [&_blockquote]:border-l-2 [&_blockquote]:border-blue-500 [&_blockquote]:pl-3 [&_blockquote]:py-1 [&_blockquote]:bg-gray-900/50 [&_blockquote]:rounded-r [&_blockquote]:text-gray-300
            [&_code]:bg-gray-950 [&_code]:text-blue-200 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:text-xs
            [&_pre]:bg-gray-950 [&_pre]:p-4 [&_pre]:rounded-xl [&_pre]:border [&_pre]:border-gray-800 [&_pre]:overflow-x-auto
          "
        >
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              table: ({ children }) => (
                <div className="overflow-x-auto rounded-xl border border-gray-700/80 my-3 bg-gray-950/60">
                  <table className="w-full text-left text-xs border-collapse">
                    {children}
                  </table>
                </div>
              ),
              thead: ({ children }) => (
                <thead className="bg-gray-900 text-gray-200">{children}</thead>
              ),
              th: ({ children }) => (
                <th className="px-3 py-2.5 font-semibold whitespace-nowrap border-b border-gray-700">
                  {children}
                </th>
              ),
              tr: ({ children }) => (
                <tr className="even:bg-gray-900/35 hover:bg-gray-800/40 transition-colors">
                  {children}
                </tr>
              ),
              td: ({ children }) => (
                <td className="px-3 py-2 text-gray-300 border-t border-gray-800/80 align-top">
                  {children}
                </td>
              ),
              a: ({ href, children }) => {
                if (href?.startsWith("#citation-")) {
                  try {
                    const { prefix, body } = JSON.parse(
                      decodeURIComponent(href.substring("#citation-".length))
                    );
                    const chipStyle =
                      CITATION_CHIP_STYLE[prefix.toUpperCase()] ||
                      CITATION_CHIP_STYLE.DOC;

                    return (
                      <button
                        type="button"
                        onClick={() =>
                          setInspectTarget(
                            parseCitationTarget(prefix, body, sources)
                          )
                        }
                        title="Click to inspect full source record"
                        className={`inline-flex items-center mx-0.5 px-1.5 py-0.5 rounded-md border text-[11px] font-mono font-medium transition cursor-pointer align-baseline ${chipStyle}`}
                      >
                        {children}
                      </button>
                    );
                  } catch {
                    return <span>{children}</span>;
                  }
                }
                return (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-400 underline hover:text-blue-300"
                  >
                    {children}
                  </a>
                );
              },
            }}
          >
            {formattedContent}
          </ReactMarkdown>
        </div>

        {!isUser && message.result && (
          <EvidencePanel
            result={message.result}
            onInspectSource={(target) => setInspectTarget(target)}
          />
        )}
      </div>

      {isUser && (
        <div className="w-9 h-9 rounded-full bg-gray-700 flex items-center justify-center shrink-0">
          <User size={19} />
        </div>
      )}

      {inspectTarget && (
        <SourceDetailModal
          target={inspectTarget}
          onClose={() => setInspectTarget(null)}
        />
      )}
    </div>
  );
}

export default Message;
