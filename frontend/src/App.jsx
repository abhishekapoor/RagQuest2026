import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import { fetchConversationHistory } from "./api";

function createConversationId() {
  return `conv-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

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
    return [
      {
        id: createConversationId(),
        title: "New Chat",
        messages: [],
      },
    ];
  });

  const [activeChatId, setActiveChatId] = useState(() => conversations[0]?.id);

  useEffect(() => {
    localStorage.setItem("ragquest-chats", JSON.stringify(conversations));
  }, [conversations]);

  const activeConversation = conversations.find(
    (chat) => chat.id === activeChatId
  );
  const activeMessageCount = activeConversation?.messages?.length ?? 0;

  // Sync from backend SQLite memory if switching to a chat with empty local messages
  useEffect(() => {
    if (!activeChatId || activeMessageCount > 0) return;

    let cancelled = false;
    fetchConversationHistory(activeChatId)
      .then((data) => {
        if (cancelled || !Array.isArray(data?.messages) || data.messages.length === 0) {
          return;
        }
        setConversations((prev) =>
          prev.map((c) =>
            c.id === activeChatId && c.messages.length === 0
              ? { ...c, messages: data.messages }
              : c
          )
        );
      })
      .catch(() => {
        // Offline or new conversation with no backend records yet
      });

    return () => {
      cancelled = true;
    };
  }, [activeChatId, activeMessageCount]);

  const handleNewChat = () => {
    const newChat = {
      id: createConversationId(),
      title: "New Chat",
      messages: [],
    };
    setConversations((prev) => [newChat, ...prev]);
    setActiveChatId(newChat.id);
    setSidebarOpen(false);
  };

  const handleMessagesChange = (updater) => {
    setConversations((prev) =>
      prev.map((chat) => {
        if (chat.id !== activeChatId) return chat;
        const messages =
          typeof updater === "function" ? updater(chat.messages) : updater;
        const firstQuestion = messages.find((m) => m.role === "user");
        return {
          ...chat,
          messages,
          title:
            chat.title === "New Chat" && firstQuestion
              ? firstQuestion.content.slice(0, 35)
              : chat.title,
        };
      })
    );
  };

  const handleDeleteChat = (chatId) => {
    if (!window.confirm("Delete this conversation?")) return;
    const remaining = conversations.filter((chat) => chat.id !== chatId);
    if (remaining.length === 0) {
      const newChat = {
        id: createConversationId(),
        title: "New Chat",
        messages: [],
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
      prev.map((chat) => (chat.id === chatId ? { ...chat, title } : chat))
    );
  };

  return (
    <div className="flex h-screen bg-[#0B1120] text-white overflow-hidden">
      <div
        className={`${
          sidebarOpen ? "fixed inset-y-0 left-0 z-40 flex" : "hidden md:flex"
        }`}
      >
        <Sidebar
          conversations={conversations}
          activeChatId={activeChatId}
          onNewChat={handleNewChat}
          onSelectChat={(id) => {
            setActiveChatId(id);
            setSidebarOpen(false);
          }}
          onDeleteChat={handleDeleteChat}
          onRenameChat={handleRenameChat}
        />
      </div>

      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {activeConversation && (
        <ChatWindow
          key={activeChatId}
          conversation={activeConversation}
          onMessagesChange={handleMessagesChange}
          onToggleSidebar={() => setSidebarOpen((v) => !v)}
        />
      )}
    </div>
  );
}

export default App;
