export const API_BASE =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error(`Health check failed: ${res.status}`);
  return res.json();
}

export async function sendChatQuestion(question, conversationId) {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      conversation_id: String(conversationId),
    }),
  });
  if (!res.ok) {
    let detail = `API request failed: ${res.status}`;
    try {
      const err = await res.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function fetchConversationHistory(conversationId) {
  const res = await fetch(
    `${API_BASE}/api/conversations/${encodeURIComponent(conversationId)}/history`
  );
  if (!res.ok) throw new Error(`History load failed: ${res.status}`);
  return res.json();
}

export async function fetchSourceDetail(sourceType, sourceId, metadata = {}) {
  if (sourceType === "pdf" || sourceType === "document") {
    const filename = metadata.source_file || sourceId.split("#")[0];
    const params = new URLSearchParams();
    if (metadata.page_number) params.set("page", String(metadata.page_number));
    if (metadata.section) params.set("section", String(metadata.section));
    const qs = params.toString() ? `?${params.toString()}` : "";
    const res = await fetch(
      `${API_BASE}/api/sources/${sourceType}/${encodeURIComponent(filename)}${qs}`
    );
    if (!res.ok) throw new Error(`Failed to load document: ${res.status}`);
    return res.json();
  }

  const encodedId = sourceId
    .split("/")
    .map((seg) => encodeURIComponent(seg))
    .join("/");
  const res = await fetch(`${API_BASE}/api/sources/${sourceType}/${encodedId}`);
  if (!res.ok) throw new Error(`Failed to load source detail: ${res.status}`);
  return res.json();
}

export function getPdfViewerUrl(filename, page) {
  const base = `${API_BASE}/api/documents/${encodeURIComponent(filename)}`;
  return page ? `${base}#page=${page}` : base;
}
