"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, ArrowRight, Blocks, Braces, Check, Code2, Database, FileCode2, Globe, LoaderCircle, Plus, Save, Search, Sparkles, Trash2 } from "lucide-react";
import { api, readJson } from "@/lib/api";
import { errorMessage, jsonObject, pretty, sourceLabels, sourceTypes, type JsonObject, type Tool } from "@/lib/types";
import { useUnsavedChanges, useWorkspace } from "@/components/workspace-provider";
import { Button } from "@/components/ui/button";
import { Badge, EmptyState, ErrorBanner, JsonEditor, Loading, PageHeader, SearchField, Tabs } from "@/components/ui/workbench";
import { AuthenticationForm, parsePolicies, PolicyFields, type PolicyDraft } from "@/components/server-settings";
import { ToolInspector } from "@/components/tool-inspector";

const sourceIcons = [Globe, Braces, Blocks, Code2, FileCode2, Database, Code2];
const emptyPolicies: PolicyDraft = { middlewares: "[]", access_control: "{}", client_auth: '{"mode":"none"}', data_masking: '{"enabled":false,"rules":[]}' };
const sourceHelp: Record<string, string> = { openapi: "Discover operations from an OpenAPI 3 specification.", rest: "Define endpoints with a REST template, hosted or inline.", graphql: "Discover queries and mutations through schema introspection.", grpc: "Use a proto definition or a service with reflection enabled.", soap: "Discover operations from a WSDL document.", db: "Inspect tables using a SQLAlchemy connection string.", sdk: "Inspect a Python module installed on the server or a local module file." };
const inlineKeys: Record<string, string> = { openapi: "spec", rest: "template", grpc: "proto_content", soap: "wsdl_content" };
type Connector = { id: string; name: string; source_type: string; source_config: JsonObject };

function Studio() {
  const params = useSearchParams();
  const { summary, notify, confirm, refresh, navigate } = useWorkspace();
  const [name, setName] = useState("");
  const [sourceType, setSourceType] = useState("openapi");
  const [mode, setMode] = useState("Endpoint");
  const [endpoint, setEndpoint] = useState("");
  const [inline, setInline] = useState("");
  const [extra, setExtra] = useState("{}");
  const [step, setStep] = useState(0);
  const [tools, setTools] = useState<Tool[]>([]);
  const [sourceSnapshot, setSourceSnapshot] = useState<JsonObject>({});
  const [authMode, setAuthMode] = useState("none");
  const [authConfig, setAuthConfig] = useState<JsonObject>({});
  const [authJson, setAuthJson] = useState("");
  const [policies, setPolicies] = useState<PolicyDraft>(emptyPolicies);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [risk, setRisk] = useState("all");
  const [enabledFilter, setEnabledFilter] = useState("all");
  const [selected, setSelected] = useState<string[]>([]);
  const [inspector, setInspector] = useState<Tool | null>(null);
  const [dirty, setDirty] = useState(false);
  const [draft, setDraft] = useState<{ name: string; sourceType: string } | null>(null);
  const [libraryQuery, setLibraryQuery] = useState("");
  const sourceChanged = useRef(false);
  const connectorId = useRef<string | null>(null);
  const draftTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useUnsavedChanges(dirty);
  const touch = () => { setDirty(true); sourceChanged.current = true; };
  const reset = useCallback(() => {
    setName(""); setSourceType("openapi"); setMode("Endpoint"); setEndpoint(""); setInline(""); setExtra("{}"); setTools([]); setStep(0); setAuthMode("none"); setAuthConfig({}); setAuthJson(""); setPolicies(emptyPolicies); setSelected([]); setError(""); setDirty(false); connectorId.current = null; sourceChanged.current = false;
  }, []);
  const loadConnector = useCallback(async (id: string) => {
    setBusy("load"); setError("");
    try {
      const all = await readJson<Connector[]>(await api.listConnectors());
      const saved = all.find(item => item.id === id); if (!saved) throw new Error("This connector no longer exists.");
      const discovered = await readJson<Tool[]>(await api.listConnectorTools(id));
      reset(); setName(saved.name); setSourceType(saved.source_type); setExtra(pretty(saved.source_config)); setSourceSnapshot(saved.source_config); setTools(discovered); setStep(discovered.length ? 2 : 0); connectorId.current = id;
      notify(`Opened ${saved.name}`);
    } catch (error) { setError(errorMessage(error)); } finally { setBusy(""); }
  }, [notify, reset]);
  const target = params.get("connector");
  const newParam = params.get("new");
  useEffect(() => { if (target) void loadConnector(target); else if (newParam) Promise.resolve().then(reset); }, [target, newParam, loadConnector, reset]);
  useEffect(() => {
    Promise.resolve().then(() => { try { const value: unknown = JSON.parse(localStorage.getItem("omb-connector-draft") || "null"); if (value && typeof value === "object" && "name" in value && "sourceType" in value && typeof value.name === "string" && typeof value.sourceType === "string") setDraft({ name: value.name, sourceType: value.sourceType }); } catch {} });
  }, []);
  useEffect(() => {
    if (!dirty) return;
    // Only explicitly allowlisted fields are persisted. Never persist arbitrary configs or credentials.
    draftTimer.current = setTimeout(() => { try { localStorage.setItem("omb-connector-draft", JSON.stringify({ name, sourceType })); } catch {} }, 600);
    return () => { if (draftTimer.current) clearTimeout(draftTimer.current); };
  }, [name, sourceType, dirty]);
  const clearDraft = () => { if (draftTimer.current) clearTimeout(draftTimer.current); setDraft(null); try { localStorage.removeItem("omb-connector-draft"); } catch {} };
  const configuration = () => {
    const config = jsonObject(extra);
    if (mode === "Inline definition" && inline.trim() && inlineKeys[sourceType]) config[inlineKeys[sourceType]] = ["openapi", "rest"].includes(sourceType) ? jsonObject(inline) : inline;
    else if (endpoint.trim()) config[sourceType === "db" ? "connection_string" : sourceType === "sdk" ? (mode === "Module file" ? "module_path" : "module") : sourceType === "grpc" && mode === "Proto URL" ? "proto_url" : "url"] = endpoint.trim();
    const keys = sourceType === "db" ? ["connection_string"] : sourceType === "sdk" ? ["module", "module_path"] : sourceType === "grpc" ? ["url", "server_endpoint", "proto_url", "proto_content"] : ["url", inlineKeys[sourceType]].filter(Boolean);
    if (!keys.some(key => config[key])) throw new Error("Add a source endpoint or definition before continuing.");
    return config;
  };
  const proceed = () => { try { if (!name.trim()) throw new Error("Give your connector a name."); setSourceSnapshot(configuration()); setError(""); setStep(1); } catch (error) { setError(errorMessage(error)); } };
  const discover = async () => {
    setBusy("discover"); setError("");
    try {
      const config = configuration();
      let id = connectorId.current;
      if (!id || sourceChanged.current) {
        const saved = await readJson<Connector>(await api.createConnector({ name: name.trim(), source_type: sourceType, source_config: config })); id = saved.id; connectorId.current = id; sourceChanged.current = false;
      }
      await readJson(await api.discoverTools(id, ""));
      const discovered = await readJson<Tool[]>(await api.listConnectorTools(id));
      setTools(discovered); setSourceSnapshot(config); setSelected([]); setStep(2); setDirty(true); await refresh(); notify(`${discovered.length} tools discovered`);
    } catch (error) { setError(errorMessage(error)); } finally { setBusy(""); }
  };
  const enrich = async () => {
    setBusy("enrich"); setError("");
    try { const result = await readJson<{ tools: Tool[] }>(await api.aiEnrich(tools)); setTools(result.tools); setDirty(true); notify("Tool descriptions enriched"); } catch (error) { setError(errorMessage(error)); } finally { setBusy(""); }
  };
  const save = async () => {
    setBusy("save"); setError("");
    try {
      if (!name.trim()) throw new Error("Give your server a name.");
      if (!tools.some(tool => tool.enabled !== false)) throw new Error("Enable at least one tool before saving.");
      const saved = await readJson<{ id: string }>(await api.createMcpServer({ name: name.trim(), source_type: sourceType, source_config: sourceSnapshot, tools: tools.map(tool => ({ ...tool, id: crypto.randomUUID() })), auth_mode: authMode, auth_config: authJson ? jsonObject(authJson) : authConfig, ...parsePolicies(policies) }));
      setDirty(false); clearDraft(); await refresh(); notify("MCP server created. Ready when you are."); await navigate(`/mcp-servers/?server=${saved.id}`, true);
    } catch (error) { setError(errorMessage(error)); } finally { setBusy(""); }
  };
  const newConnector = async () => { if (!dirty || await confirm({ title: "Start a new connector?", description: "Unsaved source details and tool edits will be discarded.", accept: "Start new", destructive: true })) { reset(); clearDraft(); } };
  const removeConnector = async (id: string, label: string) => { if (!await confirm({ title: `Delete ${label}?`, description: "This removes the connector and its discovered tools. Saved MCP servers are kept.", accept: "Delete connector", destructive: true })) return; try { await readJson(await api.deleteConnector(id)); if (connectorId.current === id) reset(); await refresh(); notify("Connector deleted"); } catch (error) { notify(errorMessage(error), "error"); } };
  const openSaved = async (id: string) => { if (!dirty || await confirm({ title: "Open saved connector?", description: "Your current unsaved edits will be discarded.", accept: "Open connector" })) await loadConnector(id); };
  const visibleTools = tools.filter(tool => `${tool.name} ${tool.description || ""}`.toLowerCase().includes(query.toLowerCase()) && (risk === "all" || tool.risk_level === risk) && (enabledFilter === "all" || (tool.enabled !== false) === (enabledFilter === "enabled")));
  const inlineAllowed = !!inlineKeys[sourceType];
  const modes = sourceType === "sdk" ? ["Module name", "Module file"] : sourceType === "grpc" ? ["Endpoint", "Proto URL", "Inline definition"] : inlineAllowed ? ["Endpoint", "Inline definition"] : ["Endpoint"];
  const endpointLabel = sourceType === "db" ? "Connection string" : sourceType === "sdk" ? mode === "Module file" ? "Module path on server" : "Python module name" : mode === "Proto URL" ? "Proto file URL" : "Source URL / endpoint";
  return <div className="page"><PageHeader eyebrow="CONNECT YOUR WORLD" title="Connector Studio" description="From a source you know to tools your AI can use." actions={<Button variant="outline" onClick={() => void newConnector()} disabled={!!busy}><Plus size={15} />New connector</Button>} />
    {draft && !dirty && !target && <div className="draft-banner"><span>Continue your draft: <strong>{draft.name || "Untitled connector"}</strong>. Only the name and source type were saved.</span><div className="actions"><Button size="sm" variant="outline" onClick={() => { setName(draft.name); setSourceType(sourceTypes.includes(draft.sourceType as typeof sourceTypes[number]) ? draft.sourceType : "openapi"); setDirty(true); setDraft(null); }}>Restore</Button><Button size="sm" variant="ghost" onClick={clearDraft}>Dismiss</Button></div></div>}
    {error && <ErrorBanner message={error} />}
    {busy === "load" ? <Loading label="Opening connector?" /> : <section className="panel"><div className="stepper" aria-label="Connector creation steps">{["Source", "Discover", "Review tools", "Save server"].map((label, index) => <button key={label} className={step === index ? "active" : ""} aria-current={step === index ? "step" : undefined} disabled={!!busy || index > step} onClick={() => setStep(index)}><span>{step > index ? <Check size={12} /> : index + 1}</span>{label}</button>)}</div>
      <div className="step-content">
      {step === 0 && <div className="stack"><div><h2>Start with your source.</h2><p className="muted" style={{marginTop:7}}>Choose an adapter and tell us where to find your API.</p></div><label className="field">Connector name<input value={name} placeholder="e.g. Customer support API" maxLength={255} onChange={event => { setName(event.target.value); touch(); }} /></label><div className="source-grid">{sourceTypes.map((type, index) => { const Icon = sourceIcons[index]; return <button type="button" className={`source-option ${sourceType === type ? "selected" : ""}`} aria-pressed={sourceType === type} key={type} onClick={() => { if (type !== sourceType) { setSourceType(type); setMode(type === "sdk" ? "Module name" : "Endpoint"); setEndpoint(""); setInline(""); setExtra("{}"); touch(); } }}><Icon size={21} /><strong>{sourceLabels[type]}</strong></button>; })}</div><p className="info-note">{sourceHelp[sourceType]}</p>{modes.length > 1 && <Tabs tabs={modes} value={mode} onChange={value => { setMode(value); touch(); }} />}
      {mode === "Inline definition" ? ["openapi", "rest"].includes(sourceType) ? <JsonEditor label={sourceType === "openapi" ? "OpenAPI specification" : "REST template"} value={inline || "{}"} onChange={value => { setInline(value); touch(); }} rows={10} /> : <label className="field">{sourceType === "grpc" ? "Proto definition" : "WSDL document"}<textarea className="code-input" rows={10} value={inline} onChange={event => { setInline(event.target.value); touch(); }} /></label> : <label className="field">{endpointLabel}<input type={sourceType === "db" ? "password" : "text"} autoComplete="off" value={endpoint} placeholder={sourceType === "sdk" ? "my_package" : sourceType === "db" ? "sqlite:///path/to/database.db" : "https://api.example.com/openapi.json"} onChange={event => { setEndpoint(event.target.value); touch(); }} /></label>}
      <details open={extra !== "{}"}><summary>Additional source configuration</summary><JsonEditor label="Source settings (JSON)" value={extra} onChange={value => { setExtra(value); touch(); }} rows={7} /><p className="muted">Headers, inline definitions, and other adapter settings. Values entered above override matching settings here.</p></details></div>}
      {step === 1 && <div className="stack"><EmptyState icon={<Search size={25} />} title="Let?s see what your source can do." description="Discovery reads your source definition and adds the available tools to this connector." /><div className="details-grid"><div className="detail-item"><small>CONNECTOR</small><strong>{name}</strong></div><div className="detail-item"><small>ADAPTER</small><strong>{sourceLabels[sourceType]}</strong></div></div><p className="info-note">Discovery contacts the configured source. Review the discovered tools before creating your MCP server.</p></div>}
      {step === 2 && <div><div className="section-heading"><div><h2>Make these tools yours.</h2><p className="muted">{tools.length} discovered ? {tools.filter(tool => tool.enabled !== false).length} enabled</p></div><Button variant="outline" size="sm" onClick={() => void enrich()} disabled={!!busy || !tools.length}><Sparkles size={14} />{busy === "enrich" ? "Enriching?" : "Enrich with AI"}</Button></div><div className="toolbar"><SearchField value={query} onChange={setQuery} placeholder="Search tools?" label="Search discovered tools" /><select aria-label="Filter tool risk" value={risk} onChange={event => setRisk(event.target.value)}><option value="all">All risk levels</option>{["read", "write", "destructive", "admin"].map(item => <option key={item}>{item}</option>)}</select><select aria-label="Filter enabled tools" value={enabledFilter} onChange={event => setEnabledFilter(event.target.value)}><option value="all">All tools</option><option value="enabled">Enabled</option><option value="disabled">Disabled</option></select></div><div className="selection-toolbar"><label className="check-label"><input type="checkbox" aria-label="Select visible tools" checked={!!visibleTools.length && visibleTools.every(tool => selected.includes(tool.id))} onChange={event => setSelected(event.target.checked ? [...new Set([...selected, ...visibleTools.map(tool => tool.id)])] : selected.filter(id => !visibleTools.some(tool => tool.id === id)))} />{selected.length ? `${selected.length} selected` : "Select visible tools"}</label><div className="actions">{[true, false].map(value => <Button key={String(value)} size="sm" variant="outline" disabled={!selected.length} onClick={() => { setTools(items => items.map(tool => selected.includes(tool.id) ? { ...tool, enabled: value } : tool)); setDirty(true); }}>{value ? "Enable" : "Disable"} selected</Button>)}</div></div>{visibleTools.length ? <div className="tool-list">{visibleTools.map(tool => <div className="tool-row" key={tool.id}><input type="checkbox" aria-label={`Select ${tool.name}`} checked={selected.includes(tool.id)} onChange={event => setSelected(ids => event.target.checked ? [...ids, tool.id] : ids.filter(id => id !== tool.id))} /><button className="tool-title" onClick={() => setInspector(tool)}><strong>{tool.name}</strong><p>{tool.description || "No description yet"}</p></button><Badge tone={tool.risk_level || "read"}>{tool.risk_level || "read"}</Badge><Badge tone={tool.enabled !== false ? "green" : "neutral"}>{tool.enabled !== false ? "Enabled" : "Disabled"}</Badge></div>)}</div> : <EmptyState icon={<Code2 size={24} />} title={tools.length ? "No tools match these filters" : "No tools discovered"} description={tools.length ? "Try another search or clear the filters." : "Check your source definition and return to discovery."} />}</div>}
      {step === 3 && <div className="stack"><div><h2>Ready for a new connection.</h2><p className="muted" style={{marginTop:7}}>Save {tools.filter(tool => tool.enabled !== false).length} enabled tools as an MCP server.</p></div><label className="field">Server name<input value={name} onChange={event => { setName(event.target.value); setDirty(true); }} /></label><AuthenticationForm mode={authMode} config={authConfig} onModeChange={value => { setAuthMode(value); setDirty(true); }} onChange={value => { setAuthConfig(value); setAuthJson(""); setDirty(true); }} /><details><summary>Authentication JSON (optional override)</summary><JsonEditor label="Complete authentication configuration" value={authJson || pretty(authConfig)} onChange={value => { setAuthJson(value); setDirty(true); }} /></details><details><summary>Advanced server policies</summary><PolicyFields value={policies} onChange={value => { setPolicies(value); setDirty(true); }} /></details></div>}
      </div><div className="workflow-footer"><Button variant="ghost" disabled={!step || !!busy} onClick={() => { setStep(value => value - 1); setError(""); }}><ArrowLeft size={14} />Back</Button><span className="muted">Step {step + 1} of 4</span>{step === 0 ? <Button onClick={proceed}>Continue <ArrowRight size={14} /></Button> : step === 1 ? <Button disabled={!!busy} onClick={() => void discover()}>{busy === "discover" ? <LoaderCircle className="spin" size={14} /> : <Search size={14} />}{busy === "discover" ? "Discovering?" : "Discover tools"}</Button> : step === 2 ? <Button disabled={!!busy || !tools.some(tool => tool.enabled !== false)} onClick={() => setStep(3)}>Configure server <ArrowRight size={14} /></Button> : <Button disabled={!!busy} onClick={() => void save()}><Save size={14} />{busy === "save" ? "Saving?" : "Save MCP server"}</Button>}</div>
    </section>}
    <section className="connector-library"><div className="section-heading"><div><h2>Your connector library</h2><small>Reopen a source and work with its discovered tools.</small></div><Badge>{summary?.counts.connectors ?? "?"} sources</Badge></div>{!!summary?.connectors.length && <div className="toolbar"><SearchField value={libraryQuery} onChange={setLibraryQuery} label="Search saved connectors" placeholder="Find a saved connector?" /></div>}<div className="library-grid">{summary?.connectors.filter(item => item.name.toLowerCase().includes(libraryQuery.toLowerCase())).map(item => <div className="panel library-card" key={item.id}><span className="resource-icon"><Blocks size={17} /></span><button className="resource-copy" onClick={() => void openSaved(item.id)} disabled={!!busy}><strong>{item.name}</strong><small>{sourceLabels[item.source_type]} ? {item.tool_count} tools</small></button><button className="icon-button" title={`Delete ${item.name}`} aria-label={`Delete ${item.name}`} disabled={!!busy} onClick={() => void removeConnector(item.id, item.name)}><Trash2 size={15} /></button></div>)}</div>{!summary?.connectors.length && <p className="muted">Your saved sources will appear here after discovery.</p>}</section>
    {inspector && <ToolInspector key={inspector.id} tool={inspector} sourceType={sourceType} sourceConfig={sourceSnapshot} authMode={authMode} authConfig={authConfig} onClose={() => setInspector(null)} onSave={async updated => { setTools(items => items.map(tool => tool.id === updated.id ? updated : tool)); setDirty(true); }} />}
  </div>;
}
export default function ConnectorsPage() { return <Suspense fallback={<Loading />}><Studio /></Suspense>; }
