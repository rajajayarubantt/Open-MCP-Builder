"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ArrowUpRight, Code2, Copy, Download, LoaderCircle, MessageSquare, Play, Plus, RefreshCw, Save, Server as ServerIcon, Square, Star, Trash2 } from "lucide-react";
import { api, readJson } from "@/lib/api";
import { dateLabel, errorMessage, jsonObject, pretty, sourceLabels, sourceTypes, type JsonObject, type Server, type Tool } from "@/lib/types";
import { AppLink, useUnsavedChanges, useWorkspace } from "@/components/workspace-provider";
import { Button } from "@/components/ui/button";
import { Badge, CodeBlock, Dialog, EmptyState, ErrorBanner, IconButton, JsonEditor, Loading, PageHeader, SearchField, Tabs } from "@/components/ui/workbench";
import { AuthenticationForm, parsePolicies, PolicyFields, type PolicyDraft } from "@/components/server-settings";
import { ToolInspector } from "@/components/tool-inspector";

function ServerManager() {
  const params = useSearchParams();
  const { summary, loading, error, refresh, notify, confirm, copy, favorites, toggleFavorite, navigate } = useWorkspace();
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [onlyFavorites, setOnlyFavorites] = useState(false);
  const [server, setServer] = useState<Server | null>(null);
  const [opening, setOpening] = useState(false);
  const [tab, setTab] = useState("Overview");
  const [toolQuery, setToolQuery] = useState("");
  const [pending, setPending] = useState<Record<string, string>>({});
  const [failures, setFailures] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [authMode, setAuthMode] = useState("none");
  const [authConfig, setAuthConfig] = useState<JsonObject>({});
  const [authJson, setAuthJson] = useState("");
  const [policies, setPolicies] = useState<PolicyDraft>({ middlewares: "[]", access_control: "{}", client_auth: "{}", data_masking: "{}" });
  const [inspector, setInspector] = useState<{ tool: Tool; tab: string } | null>(null);
  useUnsavedChanges(dirty);
  const openServer = useCallback(async (id: string) => {
    setOpening(true); setFormError("");
    try {
      const data = await readJson<Server>(await api.getMcpServer(id));
      setServer(data); setTab("Overview"); setToolQuery(""); setAuthMode(data.auth_mode); setAuthConfig(data.auth_config || {}); setAuthJson("");
      setPolicies({ middlewares: pretty(data.middlewares || []), access_control: pretty(data.access_control), client_auth: pretty(data.client_auth), data_masking: pretty(data.data_masking) }); setDirty(false);
    } catch (error) { notify(errorMessage(error), "error"); } finally { setOpening(false); }
  }, [notify]);
  const target = params.get("server");
  useEffect(() => { if (target) void openServer(target); }, [target, openServer]);
  const close = async () => { if (saving) return; if (!dirty || await confirm({ title: "Discard server changes?", description: "Your unsaved authentication and policy changes will be lost.", accept: "Discard", destructive: true })) { setDirty(false); setServer(null); } };
  const state = (id: string) => pending[id] || (summary?.running_servers[id] ? "Running" : failures[id] ? "Failed" : "Stopped");
  const runtimeAction = async (id: string, running: boolean) => {
    if (pending[id]) return;
    if (dirty && server?.id === id) { notify("Save or discard your changes before changing runtime state.", "error"); return; }
    setPending(items => ({ ...items, [id]: running ? "Stopping" : "Starting" })); setFailures(items => ({ ...items, [id]: "" }));
    try {
      if (running) await readJson(await api.stopMcpServer(id));
      else { const data = await readJson<Server>(await api.getMcpServer(id)); await readJson(await api.runMcpServer(id, { source_type: data.source_type, source_config: data.source_config, auth_mode: data.auth_mode, auth_config: data.auth_config || {} })); }
      await refresh(); notify(running ? "Server stopped" : "Server is running");
    } catch (error) { const message = errorMessage(error); setFailures(items => ({ ...items, [id]: message })); notify(message, "error"); }
    finally { setPending(items => { const next = { ...items }; delete next[id]; return next; }); }
  };
  const save = async () => {
    if (!server) return; setSaving(true); setFormError("");
    try { const auth = authJson ? jsonObject(authJson) : authConfig; const parsed = parsePolicies(policies); await readJson(await api.updateMcpServer(server.id, { auth_mode: authMode, auth_config: auth, ...parsed })); setServer(value => value ? { ...value, auth_mode: authMode, auth_config: auth, ...parsed } : value); setDirty(false); notify("Server settings saved. Restart a running server to apply changes."); }
    catch (error) { setFormError(errorMessage(error)); } finally { setSaving(false); }
  };
  const remove = async (id: string, name: string) => {
    if (!await confirm({ title: `Delete ${name}?`, description: "This stops the runtime and permanently removes the saved server and its tools.", accept: "Delete server", destructive: true })) return;
    try { await readJson(await api.deleteMcpServer(id)); if (server?.id === id) { setDirty(false); setServer(null); } await refresh(); notify("Server deleted"); } catch (error) { notify(errorMessage(error), "error"); }
  };
  const exportServer = async (id: string, name: string) => {
    try { const response = await fetch(api.exportMcpServer(id)); if (!response.ok) await readJson(response); const url = URL.createObjectURL(await response.blob()); const link = document.createElement("a"); link.href = url; link.download = `${name.replace(/[^a-zA-Z0-9_-]/g, "_")}_mcp.zip`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); notify("Server ZIP downloaded"); } catch (error) { notify(errorMessage(error), "error"); }
  };
  const filtered = (summary?.servers || []).filter(item => item.name.toLowerCase().includes(query.toLowerCase()) && (source === "all" || source === item.source_type) && (statusFilter === "all" || state(item.id).toLowerCase() === statusFilter) && (!onlyFavorites || favorites.includes(item.id))).sort((a,b) => Number(favorites.includes(b.id)) - Number(favorites.includes(a.id)));
  const running = server ? summary?.running_servers[server.id] : undefined;
  return <div className="page"><PageHeader eyebrow="YOUR TOOLS, CONNECTED" title="MCP Servers" description="A home for every server. Ready to run when you are." actions={<><Button variant="outline" onClick={() => void refresh()}><RefreshCw size={14} />Refresh</Button><Button asChild><AppLink href="/connectors/?new=1"><Plus size={15} />Create server</AppLink></Button></>} />
    {error && !summary && <ErrorBanner message={error} retry={() => void refresh()} />}
    <div className="toolbar"><SearchField label="Search servers" value={query} onChange={setQuery} placeholder="Find a server?" /><select aria-label="Filter server source" value={source} onChange={event => setSource(event.target.value)}><option value="all">All sources</option>{sourceTypes.map(type => <option value={type} key={type}>{sourceLabels[type]}</option>)}</select><select aria-label="Filter server status" value={statusFilter} onChange={event => setStatusFilter(event.target.value)}><option value="all">All statuses</option>{["running", "stopped", "starting", "stopping", "failed"].map(item => <option key={item}>{item}</option>)}</select><Button variant={onlyFavorites ? "secondary" : "outline"} aria-pressed={onlyFavorites} onClick={() => setOnlyFavorites(value => !value)}><Star size={14} />Favorites</Button></div>
    <section className="panel">{loading && !summary ? <Loading label="Loading servers?" /> : filtered.length ? <div className="table-scroll"><table className="server-table"><thead><tr><th>SERVER</th><th className="hide-mobile">SOURCE</th><th className="hide-tablet">TOOLS</th><th>STATUS</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{filtered.map(item => <tr key={item.id}><td><button className="server-name" onClick={() => void openServer(item.id)} disabled={opening}><span className="resource-icon"><ServerIcon size={18} /></span><span><strong>{item.name}</strong><small>Created {dateLabel(item.created_at)}</small></span></button></td><td className="hide-mobile"><Badge>{sourceLabels[item.source_type]}</Badge></td><td className="hide-tablet">{item.tool_count}</td><td><Badge tone={state(item.id) === "Running" ? "green" : state(item.id) === "Failed" ? "red" : pending[item.id] ? "blue" : "neutral"}>{pending[item.id] && <LoaderCircle size={10} className="spin" />}{state(item.id)}</Badge></td><td><div className="actions"><IconButton label={`${favorites.includes(item.id) ? "Unfavorite" : "Favorite"} ${item.name}`} aria-pressed={favorites.includes(item.id)} onClick={() => toggleFavorite(item.id)}><Star size={15} fill={favorites.includes(item.id) ? "currentColor" : "none"} /></IconButton><Button size="sm" variant="outline" disabled={!!pending[item.id]} onClick={() => void runtimeAction(item.id, !!summary?.running_servers[item.id])}>{summary?.running_servers[item.id] ? <Square size={12} /> : <Play size={12} />}{summary?.running_servers[item.id] ? "Stop" : "Start"}</Button><IconButton label={`Open ${item.name}`} onClick={() => void openServer(item.id)} disabled={opening}><ArrowUpRight size={15} /></IconButton></div></td></tr>)}</tbody></table></div> : <EmptyState icon={<ServerIcon size={25} />} title={summary?.servers.length ? "No servers match your view" : "A place for your next server."} description={summary?.servers.length ? "Try another search or reset your filters." : "Start with a connector, choose your tools, and save your first MCP server."}><Button asChild><AppLink href="/connectors/?new=1"><Plus size={14} />Create a server</AppLink></Button></EmptyState>}</section>
    <div className="section-heading" style={{marginTop:15}}><small>{filtered.length} servers shown</small><small>Runtime status refreshes every 5 seconds</small></div>
    {opening && <Loading label="Opening server?" />}
    {server && <Dialog open wide title={server.name} description={`${sourceLabels[server.source_type]} ? ${server.tools.length} tools`} onClose={() => void close()} className="server-sheet"><Tabs tabs={["Overview", "Tools", "Authentication", "Advanced"]} value={tab} onChange={setTab} />{formError && <ErrorBanner message={formError} />}{failures[server.id] && <ErrorBanner message={failures[server.id]} />}
      {tab === "Overview" && <div className="stack"><div className="actions"><Badge tone={running ? "green" : "neutral"}>{state(server.id)}</Badge><Button size="sm" variant="outline" disabled={!!pending[server.id] || dirty} onClick={() => void runtimeAction(server.id, !!running)}>{running ? <Square size={12} /> : <Play size={12} />}{pending[server.id] || (running ? "Stop server" : "Start server")}</Button><Button size="sm" variant="outline" disabled={!running || dirty} onClick={async () => { if (await navigate(`/playground/?server=${server.id}`)) setServer(null); }}><MessageSquare size={14} />Open Playground</Button></div><div className="details-grid"><div className="detail-item"><small>ADAPTER</small><strong>{sourceLabels[server.source_type]}</strong></div><div className="detail-item"><small>ENABLED TOOLS</small><strong>{server.tools.filter(tool => tool.enabled !== false).length} of {server.tools.length}</strong></div><div className="detail-item"><small>AUTHENTICATION</small><strong>{server.auth_mode}</strong></div><div className="detail-item"><small>CREATED</small><strong>{server.created_at ? dateLabel(server.created_at) : "?"}</strong></div></div>{running && <div><h3 className="section-heading">Connection endpoint</h3><div className="inline-endpoint"><code>{running.sse_url}</code><IconButton label="Copy server endpoint" onClick={() => void copy(running.sse_url)}><Copy size={15} /></IconButton></div><p className="muted" style={{marginTop:8}}>Use this address in an MCP client that supports SSE transport.</p></div>}<div className="info-note">Export generates a standalone ZIP. Execution support across all exported protocols is still being validated.</div><div className="actions"><Button variant="outline" onClick={() => void exportServer(server.id, server.name)}><Download size={14} />Export ZIP</Button><Button variant="ghost" onClick={() => void remove(server.id, server.name)} disabled={!!pending[server.id]}><Trash2 size={14} />Delete server</Button></div></div>}
      {tab === "Tools" && <div className="stack"><SearchField label="Search server tools" value={toolQuery} onChange={setToolQuery} placeholder="Find a tool?" /><div className="tool-list">{server.tools.filter(tool => `${tool.name} ${tool.description || ""}`.toLowerCase().includes(toolQuery.toLowerCase())).map(tool => <div className="tool-row" key={tool.id}><Code2 size={16} className="muted" /><button className="tool-title" onClick={() => setInspector({ tool, tab: "Overview" })}><strong>{tool.name}</strong><p>{tool.description}</p></button><Badge tone={tool.enabled !== false ? "green" : "neutral"}>{tool.enabled !== false ? "Enabled" : "Disabled"}</Badge><IconButton label={`Test ${tool.name}`} onClick={() => setInspector({ tool, tab: "Test" })}><Play size={14} /></IconButton></div>)}</div>{!server.tools.length && <p className="muted">No tools in this server.</p>}</div>}
      {tab === "Authentication" && <div className="stack"><AuthenticationForm mode={authMode} config={authConfig} onModeChange={value => { setAuthMode(value); setDirty(true); }} onChange={value => { setAuthConfig(value); setAuthJson(""); setDirty(true); }} /><details><summary>Complete authentication configuration</summary><JsonEditor label="Authentication JSON" value={authJson || pretty(authConfig)} onChange={value => { setAuthJson(value); setDirty(true); }} /></details></div>}
      {tab === "Advanced" && <div className="stack"><PolicyFields value={policies} onChange={value => { setPolicies(value); setDirty(true); }} /><details><summary>Source configuration (read only)</summary><CodeBlock value={pretty(server.source_config)} /></details></div>}
      <div className="dialog-actions"><Button variant="outline" disabled={saving} onClick={() => void close()}>Close</Button><Button disabled={!dirty || saving} onClick={() => void save()}><Save size={14} />{saving ? "Saving?" : "Save settings"}</Button></div>
    </Dialog>}
    {server && inspector && <ToolInspector key={inspector.tool.id} tool={inspector.tool} initialTab={inspector.tab} sourceType={server.source_type} sourceConfig={server.source_config} authMode={server.auth_mode} authConfig={server.auth_config || {}} onClose={() => setInspector(null)} onSave={async tool => { await readJson(await api.updateTool(server.id, tool.id, tool)); setServer(current => current ? { ...current, tools: current.tools.map(item => item.id === tool.id ? tool : item) } : null); await refresh(); }} />}
  </div>;
}
export default function ServersPage() { return <Suspense fallback={<Loading />}><ServerManager /></Suspense>; }
