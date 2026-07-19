import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "OpenMCPBuilder",
  description: "Enterprise MCP Gateway and Control Plane",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body suppressHydrationWarning className={`${inter.className} min-h-screen bg-black text-white selection:bg-indigo-500/30 flex`}>
        {/* Sidebar */}
        <aside className="w-64 border-r border-white/10 bg-black/50 backdrop-blur-md p-6 flex flex-col gap-6">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center font-bold">
              M
            </div>
            <h1 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-indigo-400 to-purple-400">
              OpenMCPBuilder
            </h1>
          </div>
          <nav className="flex flex-col gap-2">
            <a href="/" className="px-4 py-2 rounded-lg hover:bg-white/5 transition-colors">Dashboard</a>
            <a href="/connectors" className="px-4 py-2 rounded-lg bg-indigo-500/10 text-indigo-400 font-medium">Connector Studio</a>
            <a href="/mcp-servers" className="px-4 py-2 rounded-lg hover:bg-white/5 transition-colors">MCP Servers</a>
            <a href="/playground" className="px-4 py-2 rounded-lg hover:bg-white/5 transition-colors">Playground</a>
          </nav>
        </aside>
        
        {/* Main Content */}
        <main className="flex-1 overflow-auto bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-indigo-900/20 via-black to-black">
          {children}
        </main>
      </body>
    </html>
  );
}
