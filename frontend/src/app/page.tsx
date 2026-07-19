"use client";

export default function DashboardPage() {
  return (
    <div className="p-8 max-w-6xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
      <header>
        <h2 className="text-3xl font-bold">Dashboard</h2>
        <p className="text-zinc-400 mt-2">Overview of your MCP Gateways and Tools.</p>
      </header>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="p-6 rounded-xl border border-white/10 bg-white/5 backdrop-blur-sm">
          <h3 className="text-lg font-medium text-zinc-300">Active Connectors</h3>
          <p className="text-4xl font-bold mt-2 text-indigo-400">0</p>
        </div>
        <div className="p-6 rounded-xl border border-white/10 bg-white/5 backdrop-blur-sm">
          <h3 className="text-lg font-medium text-zinc-300">Generated Tools</h3>
          <p className="text-4xl font-bold mt-2 text-purple-400">0</p>
        </div>
        <div className="p-6 rounded-xl border border-white/10 bg-white/5 backdrop-blur-sm">
          <h3 className="text-lg font-medium text-zinc-300">Total Invocations</h3>
          <p className="text-4xl font-bold mt-2 text-green-400">0</p>
        </div>
      </div>
    </div>
  );
}
