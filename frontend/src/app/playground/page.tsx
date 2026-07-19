"use client";

import { useState, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";

export default function PlaygroundPage() {
  const [servers, setServers] = useState<any[]>([]);
  const [selectedServer, setSelectedServer] = useState<string>("");
  const [runningServers, setRunningServers] = useState<Record<string, any>>({});
  
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchServers();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const fetchServers = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/v1/mcp_servers/");
      if (res.ok) {
        const data = await res.json();
        setServers(data);
        
        // Check running status for each
        const running: Record<string, any> = {};
        for (const s of data) {
          const sRes = await fetch(`http://localhost:8000/api/v1/mcp-runtime/${s.id}/status`);
          if (sRes.ok) {
            const sData = await sRes.json();
            if (sData.status === "running") {
              running[s.id] = sData;
            }
          }
        }
        setRunningServers(running);
        if (Object.keys(running).length > 0) {
          setSelectedServer(Object.keys(running)[0]);
        }
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !selectedServer) return;
    
    const userMsg = { role: "user", content: input };
    setMessages(prev => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);
    
    try {
      const res = await fetch("http://localhost:8000/api/v1/playground/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          server_id: selectedServer,
          message: input,
          history: messages.filter(m => m.role === "user" || m.role === "assistant")
        })
      });
      
      if (res.ok) {
        const data = await res.json();
        setMessages(prev => [...prev, { role: "assistant", content: data.response }]);
      } else {
        const err = await res.json();
        setMessages(prev => [...prev, { role: "assistant", content: `Error: ${err.detail || 'Failed to communicate'}` }]);
      }
    } catch (e: any) {
      setMessages(prev => [...prev, { role: "assistant", content: `Error: ${e.message}` }]);
    }
    setIsLoading(false);
  };

  return (
    <div className="p-8 max-w-4xl mx-auto h-[calc(100vh-4rem)] flex flex-col animate-in fade-in slide-in-from-bottom-4 duration-700">
      <header className="mb-6">
        <h2 className="text-3xl font-bold">Playground</h2>
        <p className="text-zinc-400 mt-2">
          Chat with an AI agent connected to your MCP Server. The AI will autonomously invoke the server's tools to answer your queries.
        </p>
      </header>

      <div className="mb-4 flex items-center gap-4 bg-black/40 p-4 rounded-xl border border-white/10">
        <div className="font-semibold text-zinc-300">Target Server:</div>
        <select
          className="bg-black border border-white/20 rounded p-2 text-white flex-1 focus:border-indigo-500 outline-none"
          value={selectedServer}
          onChange={(e) => setSelectedServer(e.target.value)}
        >
          <option value="" disabled>Select a running server...</option>
          {servers.map(s => (
            <option key={s.id} value={s.id} disabled={!runningServers[s.id]}>
              {s.name} {runningServers[s.id] ? "(Running)" : "(Stopped)"}
            </option>
          ))}
        </select>
        {!runningServers[selectedServer] && selectedServer && (
          <div className="text-red-400 text-sm">Server is not running. Start it in MCP Servers.</div>
        )}
      </div>

      <div className="flex-1 bg-black/40 border border-white/10 rounded-xl overflow-hidden flex flex-col shadow-2xl">
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="h-full flex items-center justify-center text-zinc-500 italic">
              Start chatting. Ask the agent to use a tool from the selected server.
            </div>
          ) : (
            messages.map((m, i) => (
              <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[80%] rounded-2xl p-4 ${
                  m.role === 'user' 
                    ? 'bg-indigo-600 text-white rounded-br-none' 
                    : 'bg-zinc-800 text-zinc-200 border border-white/10 rounded-bl-none'
                }`}>
                  <div className="text-xs opacity-50 mb-1 uppercase font-semibold">{m.role}</div>
                  <div className="whitespace-pre-wrap">{m.content}</div>
                </div>
              </div>
            ))
          )}
          {isLoading && (
            <div className="flex justify-start">
              <div className="bg-zinc-800 text-zinc-400 border border-white/10 rounded-2xl rounded-bl-none p-4 flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-indigo-500 animate-bounce" />
                <div className="w-2 h-2 rounded-full bg-indigo-500 animate-bounce" style={{animationDelay: "0.2s"}} />
                <div className="w-2 h-2 rounded-full bg-indigo-500 animate-bounce" style={{animationDelay: "0.4s"}} />
                <span className="ml-2 text-sm">Agent is thinking (and possibly calling tools)...</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
        
        <div className="p-4 bg-black border-t border-white/10 flex gap-2">
          <input
            type="text"
            className="flex-1 bg-zinc-900 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-indigo-500 transition-colors"
            placeholder="Ask a question..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            disabled={!selectedServer || !runningServers[selectedServer] || isLoading}
          />
          <Button 
            onClick={handleSend}
            disabled={!selectedServer || !runningServers[selectedServer] || isLoading || !input.trim()}
            className="bg-indigo-600 hover:bg-indigo-700 px-8"
          >
            Send
          </Button>
        </div>
      </div>
    </div>
  );
}
