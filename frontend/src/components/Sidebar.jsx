import {
  BrainCircuit,
  MessageSquare,
  Plus,
  History,
  Settings,
  PanelLeftClose
} from "lucide-react";

function Sidebar() {
  return (
    <aside className="w-64 h-screen bg-[#111827] text-white
      flex flex-col border-r border-gray-800">

      {/* Logo */}
      <div className="p-5 flex items-center gap-3">
        <BrainCircuit className="text-blue-400" size={30} />
        <h1 className="text-xl font-bold">RagQuest</h1>
        <PanelLeftClose className="ml-auto text-gray-400" size={19} />
      </div>

      {/* New Chat */}
      <div className="px-4 mt-4">
        <button className="w-full flex items-center gap-3
          bg-blue-600 hover:bg-blue-700 rounded-lg
          px-4 py-3 transition">
          <Plus size={19} />
          <span>New Chat</span>
        </button>
      </div>

      {/* Navigation */}
      <div className="px-5 mt-8">
        <p className="text-xs text-gray-500 uppercase mb-4">
          Workspace
        </p>

        <div className="flex items-center gap-3 text-gray-300
          hover:text-white cursor-pointer mb-5">
          <MessageSquare size={19} />
          <span>Chat</span>
        </div>

        <div className="flex items-center gap-3 text-gray-300
          hover:text-white cursor-pointer">
          <History size={19} />
          <span>History</span>
        </div>
      </div>

      {/* Bottom */}
      <div className="mt-auto p-5 border-t border-gray-800">
        <div className="flex items-center gap-3 text-gray-400
          hover:text-white cursor-pointer">
          <Settings size={19} />
          <span>Settings</span>
        </div>
      </div>

    </aside>
  );
}

export default Sidebar;