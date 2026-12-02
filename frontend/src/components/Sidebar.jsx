
import { useState } from "react";

import {
  BrainCircuit,
  MessageSquare,
  Plus,
  Settings,
  Database,
  Pencil,
  Trash2,
  Check,
  X
} from "lucide-react";

function Sidebar({
  conversations,
  activeChatId,
  onNewChat,
  onSelectChat,
  onDeleteChat,
  onRenameChat
}) {
  const [editingId, setEditingId] = useState(null);
  const [editTitle, setEditTitle] = useState("");

  const startEditing = (chat) => {
    setEditingId(chat.id);
    setEditTitle(chat.title);
  };

  const saveTitle = (chatId) => {
    if (editTitle.trim()) {
      onRenameChat(chatId, editTitle);
    }

    setEditingId(null);
  };

  return (
    <aside className="w-64 h-screen shrink-0 bg-[#111827]
      text-white flex flex-col border-r border-gray-800">

      {/* Logo */}
      <div className="p-5 flex items-center gap-3">
        <BrainCircuit className="text-blue-400" size={30} />
        <h1 className="text-xl font-bold">RagQuest</h1>
      </div>

      {/* New Chat */}
      <div className="px-4 mt-4">
        <button
          onClick={onNewChat}
          className="w-full flex items-center gap-3
            bg-blue-600 hover:bg-blue-700 rounded-lg
            px-4 py-3 transition"
        >
          <Plus size={19} />
          <span>New Chat</span>
        </button>
      </div>

      {/* Chat History */}
      <div className="flex-1 overflow-y-auto px-4 mt-8">
        <p className="text-xs text-gray-500 uppercase mb-4 px-1">
          Recent Chats
        </p>

        <div className="space-y-1">
          {conversations.map((chat) => (
            <div
              key={chat.id}
              className={`group flex items-center gap-1
                rounded-lg px-2 transition
                ${
                  activeChatId === chat.id
                    ? "bg-gray-800"
                    : "hover:bg-gray-800/60"
                }`}
            >
              {editingId === chat.id ? (
                <form
                  className="flex-1 flex items-center gap-1 py-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    saveTitle(chat.id);
                  }}
                >
                  <input
                    autoFocus
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Escape") {
                        setEditingId(null);
                      }
                    }}
                    className="w-full min-w-0 bg-gray-900
                      border border-blue-500 rounded px-2 py-1
                      text-xs outline-none"
                  />

                  <button type="submit" title="Save title">
                    <Check size={15} className="text-green-400" />
                  </button>

                  <button
                    type="button"
                    onClick={() => setEditingId(null)}
                    title="Cancel"
                  >
                    <X size={15} className="text-gray-400" />
                  </button>
                </form>
              ) : (
                <>
                  <button
                    onClick={() => onSelectChat(chat.id)}
                    className="flex-1 min-w-0 flex items-center
                      gap-3 py-3 text-left text-sm"
                  >
                    <MessageSquare
                      size={16}
                      className="shrink-0 text-gray-400"
                    />

                    <span className={`truncate ${
                      activeChatId === chat.id
                        ? "text-white"
                        : "text-gray-400"
                    }`}>
                      {chat.title}
                    </span>
                  </button>

                  <div className="flex items-center
                    opacity-0 group-hover:opacity-100
                    focus-within:opacity-100 transition">

                    <button
                      onClick={() => startEditing(chat)}
                      className="p-1.5 text-gray-400
                        hover:text-blue-400"
                      title="Rename conversation"
                    >
                      <Pencil size={14} />
                    </button>

                    <button
                      onClick={() => onDeleteChat(chat.id)}
                      className="p-1.5 text-gray-400
                        hover:text-red-400"
                      title="Delete conversation"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
