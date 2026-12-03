import { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  Database,
  FileText,
  Network,
  LoaderCircle,
  ShieldCheck,
  Menu,
} from "lucide-react";

import Message from "./Message";
import ChatInput from "./ChatInput";
import { fetchHealth, sendChatQuestion } from "../api";

const STARTER_PROMPTS = [
  {
    title: "Multi-Source Investigation",
    query: "What happened to creator CR-208's Q3 payout?",
    Icon: Network,
    color: "text-blue-400",
  },
  {
    title: "Policy Lookup (PDF)",
    query: "What does the creator monetization policy say about Partner tier?",
    Icon: FileText,
    color: "text-purple-400",
  },
  {
    title: "Structured Query (SQL)",
    query: "Show all payouts above ₹50,000.",
    Icon: Database,
    color: "text-emerald-400",
  },
];

function ChatWindow({ conversation, onMessagesChange, onToggleSidebar }) {
  const messages = conversation.messages || [];
  const setMessages = onMessagesChange;
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState({ status: "checking" });
  const bottomRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((data) => {
        if (!cancelled) setHealth(data);
      })
      .catch(() => {
        if (!cancelled) setHealth({ status: "offline" });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, loading]);

  const sendMessage = async (question) => {
    const userMessage = { role: "user", content: question };
    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      const data = await sendChatQuestion(question, conversation.id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          result: data,
        },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Request failed: ${error.message}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const isEmpty = messages.length === 0;
  const isHealthy = health.status === "healthy";

  return (
    <main className="flex-1 min-w-0 flex flex-col bg-[#0B1120] text-white">
      <header className="h-[68px] shrink-0 px-4 md:px-8 border-b border-white/5 flex items-center justify-between bg-[#0B1120]/90">
        <div className="flex items-center gap-3 min-w-0">
          {onToggleSidebar && (
            <button
              type="button"
              onClick={onToggleSidebar}
              className="md:hidden p-2 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800"
              aria-label="Toggle sidebar"
            >
              <Menu size={20} />
            </button>
          )}
          <h2 className="font-semibold text-sm truncate">
            {isEmpty ? "New Conversation" : conversation.title || "Chat"}
          </h2>
        </div>

        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs ${
            isHealthy
              ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400"
              : health.status === "offline"
              ? "bg-red-500/10 border-red-500/20 text-red-400"
              : "bg-gray-800 border-gray-700 text-gray-400"
          }`}
        >
          <span
            className={`w-2 h-2 rounded-full ${
              isHealthy
                ? "bg-emerald-400"
                : health.status === "offline"
                ? "bg-red-400"
                : "bg-gray-400 animate-pulse"
            }`}
          />
          <span>
            {isHealthy
              ? `Backend ready (${(health.vector_count || 0).toLocaleString()} chunks)`
              : health.status === "offline"
              ? "Backend offline"
              : "Checking backend..."}
          </span>
        </div>
      </header>

      <section className="flex-1 overflow-y-auto">
        {isEmpty ? (
          <div className="min-h-full flex flex-col items-center justify-center px-5 py-12">
            <div className="w-16 h-16 rounded-2xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center mb-6">
              <Sparkles size={32} className="text-blue-400" />
            </div>

            <h1 className="text-3xl md:text-4xl font-bold tracking-tight text-center">
              Ask <span className="text-blue-400">RagQuest</span>
            </h1>

            <p className="text-gray-400 text-sm md:text-base text-center mt-3 max-w-lg leading-7">
              Evidence-grounded enterprise assistant for Media Wave Interactive.
              Searches PDFs, emails, attachments, Slack, system logs, and SQLite.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 w-full max-w-4xl mt-10">
              {STARTER_PROMPTS.map(({ title, query, Icon, color }) => (
                <button
                  key={title}
                  type="button"
                  onClick={() => sendMessage(query)}
                  disabled={loading}
                  className="text-left p-4 rounded-xl bg-gray-900/80 hover:bg-gray-800 border border-gray-800 hover:border-blue-500/40 transition space-y-2"
                >
                  <div className="flex items-center gap-2 text-xs font-semibold text-gray-300">
                    <Icon size={16} className={color} />
                    <span>{title}</span>
                  </div>
                  <p className="text-xs text-gray-400 leading-5">{query}</p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
            {messages.map((message, index) => (
              <Message key={index} message={message} />
            ))}

            {loading && (
              <div className="flex items-center gap-3 text-gray-400 text-sm py-4">
                <LoaderCircle size={20} className="animate-spin text-blue-400" />
                <span>
                  Searching PDFs, emails, Slack, logs, and SQLite & synthesizing grounded answer...
                </span>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </section>

      <footer className="shrink-0 border-t border-white/5 bg-[#0B1120] px-4 md:px-8 py-4">
        <div className="max-w-4xl mx-auto">
          <ChatInput onSend={sendMessage} loading={loading} />
          <div className="flex items-center justify-center gap-2 mt-2 text-gray-500 text-[11px]">
            <ShieldCheck size={13} />
            <span>Every factual claim is linked to retrieved enterprise evidence.</span>
          </div>
        </div>
      </footer>
    </main>
  );
}

export default ChatWindow;
