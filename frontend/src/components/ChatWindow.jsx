
import { useState } from "react";
import {
  Sparkles,
  Database,
  FileText,
  Network,
  LoaderCircle,
  ShieldCheck
} from "lucide-react";

import Message from "./Message";
import ChatInput from "./ChatInput";

const suggestions = [
  {
    icon: Database,
    title: "Database intelligence",
    description: "Explore creators, payouts and transactions.",
    question: "How many creators belong to each tier?"
  },
  {
    icon: FileText,
    title: "Document intelligence",
    description: "Find information in company policies.",
    question: "What security measures protect object storage?"
  },
  {
    icon: Network,
    title: "Hybrid intelligence",
    description: "Combine database and document evidence.",
    question: "Explain frozen payouts and the related policy."
  }
];

function ChatWindow({ conversation, onMessagesChange }) {
  const messages = conversation.messages || [];
  const setMessages = onMessagesChange;
  const [loading, setLoading] = useState(false);

  const sendMessage = async (question) => {
    const userMessage = {
      role: "user",
      content: question
    };

    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/api/chat",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({ question })
        }
      );

      if (!response.ok) {
        throw new Error(`API request failed: ${response.status}`);
      }

      const data = await response.json();

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          result: data
        }
      ]);

    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Something went wrong: ${error.message}`
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const isEmpty = messages.length === 0;

  return (
    <main className="flex-1 min-w-0 flex flex-col bg-[#0B1120] text-white">

      {/* Header */}
      <header className="h-[68px] shrink-0 px-6 md:px-8
        border-b border-white/5 flex items-center justify-between
        bg-[#0B1120]/90">

        <div>
          <h2 className="font-semibold text-sm">
            {isEmpty ? "New Conversation" : "Chat"}
          </h2>
          <p className="text-xs text-gray-500">
            Enterprise Knowledge Assistant
          </p>
        </div>

        <div className="flex items-center gap-2 px-3 py-2
          rounded-full bg-emerald-500/10 border border-emerald-500/20">
          <span className="w-2 h-2 rounded-full bg-emerald-400" />
          <span className="text-xs text-emerald-400">
            Backend ready
          </span>
        </div>
      </header>

      {/* Main content */}
      <section className="flex-1 overflow-y-auto">

        {isEmpty ? (

          <div className="min-h-full flex flex-col items-center
            justify-center px-5 py-12">

            <div className="w-16 h-16 rounded-2xl
              bg-blue-500/10 border border-blue-500/20
              flex items-center justify-center mb-6">
              <Sparkles size={32} className="text-blue-400" />
            </div>

            <h1 className="text-3xl md:text-4xl font-bold
              tracking-tight text-center">
              Ask <span className="text-blue-400">RagQuest</span>
            </h1>

            <p className="text-gray-400 text-sm md:text-base
              text-center mt-3 max-w-lg leading-7">
              Your intelligent enterprise knowledge assistant.
              Ask questions about company data, documents and operations.
            </p>

            {/* Suggestion cards */}
            <div className="grid grid-cols-1 md:grid-cols-3
              gap-4 w-full max-w-4xl mt-12">

              {suggestions.map((item) => {
                const Icon = item.icon;

                return (
                  <button
                    key={item.title}
                    onClick={() => sendMessage(item.question)}
                    className="text-left p-5 rounded-2xl
                      bg-[#111C2E] border border-white/5
                      hover:border-blue-500/40 hover:bg-[#17243A]
                      transition-all duration-200 group"
                  >
                    <div className="w-10 h-10 rounded-xl
                      bg-blue-500/10 flex items-center
                      justify-center mb-4">
                      <Icon size={21}
                        className="text-blue-400" />
                    </div>

                    <h3 className="text-sm font-semibold
                      text-gray-100 group-hover:text-blue-300">
                      {item.title}
                    </h3>

                    <p className="text-xs text-gray-500
                      mt-2 leading-5">
                      {item.description}
                    </p>
                  </button>
                );
              })}

            </div>

          </div>

        ) : (

          <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
            {messages.map((message, index) => (
              <Message
                key={index}
                message={message}
              />
            ))}

            {loading && (
              <div className="flex items-center gap-3
                text-gray-400 text-sm py-4">
                <LoaderCircle
                  size={20}
                  className="animate-spin text-blue-400"
                />
                RagQuest is analyzing your question...
              </div>
            )}
          </div>

        )}

      </section>

      {/* Input area */}
      <footer className="shrink-0 border-t border-white/5
        bg-[#0B1120] px-4 md:px-8 py-4">

        <div className="max-w-4xl mx-auto">
          <ChatInput
            onSend={sendMessage}
            loading={loading}
          />

          <div className="flex items-center justify-center
            gap-2 mt-3 text-gray-600 text-[11px]">
            <ShieldCheck size={13} />
            
          </div>
        </div>

      </footer>

    </main>
  );
}

export default ChatWindow;
