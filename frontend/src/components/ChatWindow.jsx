import { useState } from "react";
import Message from "./Message";
import ChatInput from "./ChatInput";
import { LoaderCircle } from "lucide-react";

function ChatWindow() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  const sendMessage = async (question) => {
    const userMessage = {
      role: "user",
      content: question
    };

    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      const response = await fetch("http://127.0.0.1:8000/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ question })
      });

      if (!response.ok) {
        throw new Error(`API request failed: ${response.status}`);
      }

      const data = await response.json();

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          result:data
        }
      ]);

    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Error: ${error.message}. Please check whether the backend is running.`
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col min-w-0">

      <header className="h-16 border-b border-gray-800 flex items-center px-8">
        <h2 className="font-semibold text-lg">New Chat</h2>
        <span className="ml-auto text-xs text-green-400">
          ● API Connected
        </span>
      </header>

      <div className="flex-1 overflow-y-auto p-8">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center">
            <h1 className="text-4xl font-bold mb-4">
              Ask <span className="text-blue-400">RagQuest</span>
            </h1>
            <p className="text-gray-400">
              Explore company data, documents and operations.
            </p>
          </div>
        ) : (
          <div className="max-w-4xl mx-auto">
            {messages.map((message, index) => (
              <Message key={index} message={message} />
            ))}

            {loading && (
              <div className="flex items-center gap-3 text-gray-400">
                <LoaderCircle className="animate-spin" size={20} />
                RagQuest is thinking...
              </div>
            )}
          </div>
        )}
      </div>

      <div className="p-6 border-t border-gray-800">
        <div className="max-w-4xl mx-auto">
          <ChatInput onSend={sendMessage} loading={loading} />
        </div>
      </div>

    </div>
  );
}

export default ChatWindow;