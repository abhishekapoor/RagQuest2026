
import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [conversations, setConversations] = useState(() => {
    const saved = localStorage.getItem("ragquest-chats");

    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      } catch {
        console.error("Could not load chat history");
      }
    }

    return [{
      id: Date.now(),
      title: "New Chat",
      messages: []
    }];
  });

  const [activeChatId, setActiveChatId] = useState(
    () => conversations[0]?.id
  );

  // Persist conversations
  useEffect(() => {
    localStorage.setItem(
      "ragquest-chats",
      JSON.stringify(conversations)
    );
  }, [conversations]);

  const activeConversation = conversations.find(
    (chat) => chat.id === activeChatId
  );

  // Create a fresh conversation
  const handleNewChat = () => {
    const newChat = {
      id: Date.now(),
      title: "New Chat",
      messages: []
    };

    setConversations((prev) => [newChat, ...prev]);
    setActiveChatId(newChat.id);
  };

  // Update messages and automatically generate a title
  const handleMessagesChange = (updater) => {
    setConversations((prev) =>
      prev.map((chat) => {
        if (chat.id !== activeChatId) return chat;

        const messages =
          typeof updater === "function"
            ? updater(chat.messages)
            : updater;

        const firstQuestion = messages.find(
          (message) => message.role === "user"
        );

        return {
          ...chat,
          messages,
          title:
            chat.title === "New Chat" && firstQuestion
              ? firstQuestion.content.slice(0, 35)
              : chat.title
        };
      })
    );
  };

  const handleDeleteChat = (chatId) => {
      if (!window.confirm("Delete this conversation?")) return;

      const remaining = conversations.filter(
        (chat) => chat.id !== chatId
      );

      if (remaining.length === 0) {
        const newChat = {
          id: Date.now(),
          title: "New Chat",
          messages: []
        };

        setConversations([newChat]);
        setActiveChatId(newChat.id);
        return;
      }

      setConversations(remaining);

      if (activeChatId === chatId) {
        setActiveChatId(remaining[0].id);
      }
    };

    const handleRenameChat = (chatId, newTitle) => {
      const title = newTitle.trim();

      if (!title) return;

      setConversations((prev) =>
        prev.map((chat) =>
          chat.id === chatId
            ? { ...chat, title }
            : chat
        )
      );
    };
  return (
    <div className="flex h-screen bg-[#0B1120] text-white">
      <Sidebar
        conversations={conversations}
        activeChatId={activeChatId}
        onNewChat={handleNewChat}
        onSelectChat={setActiveChatId}
        onDeleteChat={handleDeleteChat}
        onRenameChat={handleRenameChat}
      />

      {activeConversation && (
        <ChatWindow
          key={activeChatId}
          conversation={activeConversation}
          onMessagesChange={handleMessagesChange}
        />
      )}
    </div>
  );
}

export default App;
