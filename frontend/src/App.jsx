import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";

function App() {
  return (
    <div className="flex h-screen bg-[#0B1120] text-white">
      <Sidebar />
      <ChatWindow/>
      <main className="flex-1 flex flex-col items-center
        justify-center p-8">

        <div className="max-w-2xl text-center">
          <h2 className="text-4xl font-bold mb-4">
            Welcome to <span className="text-blue-400">
              RagQuest
            </span>
          </h2>

          <p className="text-gray-400 text-lg">
            Your intelligent enterprise knowledge assistant.
            Ask questions about company data, documents and operations.
          </p>
        </div>

      </main>
    </div>
  );
}

export default App;