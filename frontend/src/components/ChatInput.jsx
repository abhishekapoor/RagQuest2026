import { useState } from "react";
import { Send } from "lucide-react";

function ChatInput({ onSend, loading }) {
  const [question, setQuestion] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();

    if (!question.trim() || loading) return;

    onSend(question.trim());
    setQuestion("");
  };

  return (
    <form onSubmit={handleSubmit} className="w-full">
      <div className="flex items-center gap-3 bg-gray-800 border border-gray-700 rounded-2xl p-3">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask RagQuest anything..."
          className="flex-1 bg-transparent outline-none text-white px-2 placeholder-gray-500"
          disabled={loading}
        />

        <button
          type="submit"
          disabled={!question.trim() || loading}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-40 p-3 rounded-xl transition"
        >
          <Send size={19} />
        </button>
      </div>

      <p className="text-center text-gray-500 text-xs mt-3">
        RagQuest can make mistakes. Verify important information.
      </p>
    </form>
  );
}

export default ChatInput;