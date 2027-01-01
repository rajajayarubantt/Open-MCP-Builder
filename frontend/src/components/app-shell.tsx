"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Activity, ArrowUpRight, Blocks, ChevronRight, Command, House, Keyboard, Menu, MessageSquare, Monitor, Moon, PanelLeftClose, PanelLeftOpen, Plus, Search, Server, Sun, Workflow } from "lucide-react";
import { AppLink, useWorkspace, WorkspaceProvider } from "./workspace-provider";
import { Dialog, IconButton, SearchField } from "./ui/workbench";

const navigation = [
  { href: "/", title: "Overview", icon: House },
  { href: "/connectors/", title: "Connector Studio", icon: Blocks },
  { href: "/mcp-servers/", title: "MCP Servers", icon: Server },
  { href: "/playground/", title: "Playground", icon: MessageSquare },
];
type Appearance = "system" | "light" | "dark";
const normalize = (path: string) => path.replace(/\/$/, "") || "/";

function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { summary, error, loading, refresh, navigate } = useWorkspace();
  const [collapsed, setCollapsed] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [palette, setPalette] = useState(false);
  const [help, setHelp] = useState(false);
  const [search, setSearch] = useState("");
  const [appearance, setAppearance] = useState<Appearance>("system");
  const content = useRef<HTMLElement>(null);
  const title = navigation.find(item => normalize(item.href) === normalize(pathname))?.title || "Workspace";

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const update = () => {
      let mode: Appearance = "system";
      try { const saved = localStorage.getItem("omb-appearance"); if (saved === "light" || saved === "dark") mode = saved; } catch { /* default follows system */ }
      setAppearance(mode);
      document.documentElement.classList.toggle("dark", mode === "dark" || (mode === "system" && media.matches));
    };
    Promise.resolve().then(() => { update(); try { setCollapsed(localStorage.getItem("omb-sidebar") === "collapsed"); } catch {} });
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  useEffect(() => { content.current?.scrollTo(0, 0); }, [pathname]);
  useEffect(() => {
    const handle = (event: KeyboardEvent) => { if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); setPalette(open => !open); setSearch(""); } };
    document.addEventListener("keydown", handle);
    return () => document.removeEventListener("keydown", handle);
  }, []);
  const changeAppearance = (value: Appearance) => {
    setAppearance(value); try { localStorage.setItem("omb-appearance", value); } catch {}
    document.documentElement.classList.toggle("dark", value === "dark" || (value === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches));
  };
  const toggleSidebar = () => { setCollapsed(value => { try { localStorage.setItem("omb-sidebar", value ? "expanded" : "collapsed"); } catch {} return !value; }); };
  const commands = [
    ...navigation.map(item => ({ title: item.title, detail: "Navigate", href: item.href, icon: item.icon })),
    { title: "Create connector", detail: "New workflow", href: "/connectors/?new=1", icon: Plus },
    ...(summary?.servers || []).map(item => ({ title: item.name, detail: "MCP server", href: `/mcp-servers/?server=${encodeURIComponent(item.id)}`, icon: Server })),
    ...(summary?.connectors || []).map(item => ({ title: item.name, detail: "Saved connector", href: `/connectors/?connector=${encodeURIComponent(item.id)}`, icon: Blocks })),
  ].filter(item => `${item.title} ${item.detail}`.toLowerCase().includes(search.toLowerCase()));
  const go = async (href: string) => { setPalette(false); if (await navigate(href)) setMobile(false); };
  const nav = (drawer = false) => <nav aria-label={drawer ? "Mobile navigation" : "Main navigation"}>{navigation.map(item => <AppLink key={item.href} href={item.href} title={collapsed && !drawer ? item.title : undefined}
    aria-current={normalize(pathname) === normalize(item.href) ? "page" : undefined} className={`nav-item ${normalize(pathname) === normalize(item.href) ? "selected" : ""}`}
    onClick={drawer ? event => { event.preventDefault(); void go(item.href); } : undefined}><item.icon size={19} /><span>{item.title}</span>{item.href === "/mcp-servers/" && !!summary?.counts.running && <span className="nav-count">{summary.counts.running}</span>}</AppLink>)}</nav>;
  return <div className={`app-shell ${collapsed ? "is-collapsed" : ""}`}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className="sidebar">
      <AppLink href="/" className="brand" aria-label="OpenMCPBuild overview"><span className="brand-symbol"><Workflow size={23} /></span><span className="brand-text">OpenMCP<span>BUILD</span></span></AppLink>
      <div className="workspace-label"><span className="workspace-avatar">L</span><div><strong>Local workspace</strong><small>Your personal control center</small></div></div>
      <div className="nav-label">WORKSPACE</div>{nav()}
      <div className="sidebar-note"><span className="mini-symbol"><Blocks size={20} /></span><strong>From API to possibility.</strong><p>Connect your tools.<br />Build something useful.</p><AppLink href="/connectors/?new=1">Create a connector <ArrowUpRight size={14} /></AppLink></div>
      <footer className="sidebar-footer"><button className="nav-item" onClick={() => setHelp(true)} title="Keyboard shortcuts"><Keyboard size={18} /><span>Shortcuts & help</span></button><div className="appearance-switch" role="group" aria-label="Appearance">{(["light", "dark", "system"] as Appearance[]).map((mode, index) => { const Icon = [Sun, Moon, Monitor][index]; return <button key={mode} onClick={() => changeAppearance(mode)} aria-label={`${mode} appearance`} aria-pressed={appearance === mode} title={`${mode[0].toUpperCase()}${mode.slice(1)} appearance`}><Icon size={16} /></button>; })}</div><div className="sidebar-version">OpenMCPBuild <span>v0.1</span></div></footer>
    </aside>
    <div className="app-body"><header className="topbar"><div className="topbar-start"><span className="desktop-only"><IconButton label={collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={toggleSidebar}>{collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}</IconButton></span><span className="mobile-only"><IconButton label="Open navigation" onClick={() => setMobile(true)}><Menu size={20} /></IconButton></span><span className="breadcrumb-root">Workspace</span><ChevronRight size={13} className="breadcrumb-root" /><strong>{title}</strong></div><div className="topbar-end"><button className="global-search" onClick={() => { setSearch(""); setPalette(true); }} aria-label="Search workspace"><Search size={16} /><span>Search anything…</span><kbd>⌘ K</kbd></button><button className={`connection-state ${error ? "offline" : ""}`} onClick={() => void refresh()} title={error ? "Connection unavailable. Click to retry." : "Refresh workspace status"}><i /><span>{loading ? "Connecting" : error ? "Reconnect" : "Connected"}</span></button></div></header>
      <main id="main-content" ref={content} className="main-content" tabIndex={-1}>{error && summary && <div className="stale-banner" role="status">Connection interrupted. Showing the last available data. <button onClick={() => void refresh()}>Retry</button></div>}{children}</main>
    </div>
    {mobile && <Dialog open title="Workspace" onClose={() => setMobile(false)} className="navigation-drawer">{nav(true)}<label className="field">Appearance<select value={appearance} onChange={event => changeAppearance(event.target.value as Appearance)}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></label></Dialog>}
    {palette && <Dialog open title="Go somewhere. Make something." description="Search pages, connectors, and servers." onClose={() => setPalette(false)} className="command-dialog"><SearchField value={search} onChange={setSearch} label="Search commands" placeholder="What would you like to do?" /><div className="command-results" onKeyDown={event => { if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return; const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button")); const index = buttons.indexOf(document.activeElement as HTMLButtonElement); if (buttons.length) { event.preventDefault(); buttons[(index + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length].focus(); } }}>{commands.map((item, index) => <button key={`${item.href}-${index}`} onClick={() => void go(item.href)}><span className="command-icon"><item.icon size={18} /></span><span><strong>{item.title}</strong><small>{item.detail}</small></span><ArrowUpRight size={15} /></button>)}{!commands.length && <p className="muted">No matching commands or resources.</p>}</div><div className="command-footer"><span><kbd>↑</kbd><kbd>↓</kbd> move between results</span><span><kbd>esc</kbd> close</span></div></Dialog>}
    {help && <Dialog open title="A little less clicking." onClose={() => setHelp(false)}><div className="shortcut-row"><span>Open command palette</span><kbd>⌘ / Ctrl + K</kbd></div><div className="shortcut-row"><span>Move through controls</span><kbd>Tab</kbd></div><div className="shortcut-row"><span>Close a dialog</span><kbd>Esc</kbd></div><div className="shortcut-row"><span>Send a chat message</span><kbd>Enter</kbd></div><div className="shortcut-row"><span>New line in chat</span><kbd>Shift + Enter</kbd></div><p className="muted">Start in Connector Studio, review the discovered tools, then save and run your MCP server.</p><a className="text-button" href="/docs" target="_blank" rel="noreferrer"><Activity size={15} /> Open API documentation <ArrowUpRight size={14} /></a></Dialog>}
  </div>;
}
export default function AppShell({ children }: { children: ReactNode }) { return <WorkspaceProvider><Shell>{children}</Shell></WorkspaceProvider>; }
