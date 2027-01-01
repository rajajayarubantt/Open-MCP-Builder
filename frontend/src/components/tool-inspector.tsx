"use client";

import { useEffect, useState } from "react";
import { Copy, Play, Save } from "lucide-react";
import { api, readJson } from "@/lib/api";
import { errorMessage, jsonObject, pretty, type JsonObject, type Tool } from "@/lib/types";
import { useWorkspace } from "./workspace-provider";
import { Button } from "./ui/button";
import { Badge, CodeBlock, Dialog, ErrorBanner, JsonEditor, Tabs } from "./ui/workbench";

export function ToolInspector({ tool, sourceType, sourceConfig, authMode, authConfig, onSave, onClose, initialTab = "Overview" }: {
  tool: Tool; sourceType: string; sourceConfig: JsonObject; authMode: string; authConfig: JsonObject;
  onSave: (tool: Tool) => Promise<void>; onClose: () => void; initialTab?: string;
}) {
  const { notify, confirm, copy } = useWorkspace();
  const [tab, setTab] = useState(initialTab);
  const [description, setDescription] = useState(tool.description || "");
  const [scopes, setScopes] = useState((tool.required_scopes || []).join(", "));
  const [enabled, setEnabled] = useState(tool.enabled !== false);
  const initialAdvanced = pretty({ retry_policy: tool.retry_policy || {}, rate_limit_policy: tool.rate_limit_policy || {}, middlewares: tool.middlewares || [], access_control: tool.access_control || {} });
  const [advanced, setAdvanced] = useState(initialAdvanced);
  const [input, setInput] = useState("{}");
  const [result, setResult] = useState<unknown>();
  const [elapsed, setElapsed] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const dirty = description !== (tool.description || "") || scopes !== (tool.required_scopes || []).join(", ") || enabled !== (tool.enabled !== false) || advanced !== initialAdvanced;
  useEffect(() => { if (!dirty) return; const handler = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; }; window.addEventListener("beforeunload", handler); return () => window.removeEventListener("beforeunload", handler); }, [dirty]);
  const close = async () => { if (busy) return; if (!dirty || await confirm({ title: "Discard tool changes?", description: "Your unsaved tool edits will be lost.", accept: "Discard", destructive: true })) onClose(); };
  const save = async () => {
    setError(""); setBusy("save");
    try {
      const policies = jsonObject(advanced);
      for (const key of ["retry_policy", "rate_limit_policy", "access_control"]) if (!policies[key] || typeof policies[key] !== "object" || Array.isArray(policies[key])) throw new Error(`${key} must be an object.`);
      if (!Array.isArray(policies.middlewares)) throw new Error("middlewares must be an array.");
      await onSave({ ...tool, description, required_scopes: scopes.split(",").map(item => item.trim()).filter(Boolean), enabled,
        retry_policy: policies.retry_policy as JsonObject, rate_limit_policy: policies.rate_limit_policy as JsonObject,
        access_control: policies.access_control as JsonObject, middlewares: policies.middlewares as JsonObject[] });
      notify("Tool changes saved"); onClose();
    } catch (error) { setError(errorMessage(error)); } finally { setBusy(""); }
  };
  const test = async () => {
    setError(""); setBusy("test"); const start = performance.now();
    try { const data = await readJson<Record<string, unknown>>(await api.testTool({ tool, source_type: sourceType, source_config: sourceConfig, auth_mode: authMode, auth_config: authConfig, input_data: jsonObject(input) })); setResult(data); if (data.error || (typeof data.status === "number" && data.status >= 400)) setError(typeof data.error === "string" ? data.error : `Source returned status ${data.status}`); }
    catch (error) { setError(errorMessage(error)); } finally { setElapsed(Math.round(performance.now() - start)); setBusy(""); }
  };
  return <Dialog open wide title={tool.name} description="Inspect, configure, and test this tool." onClose={() => void close()}><Tabs tabs={["Overview", "Schema", "Test"]} value={tab} onChange={setTab} />{error && <ErrorBanner message={error} />}
    {tab === "Overview" && <div className="stack"><div className="actions"><Badge tone={tool.risk_level || "read"}>{tool.risk_level || "read"}</Badge><label className="check-label"><input type="checkbox" checked={enabled} onChange={event => setEnabled(event.target.checked)} />Enabled</label></div><label className="field">Description<textarea rows={4} value={description} onChange={event => setDescription(event.target.value)} /></label><label className="field">Required scopes<input value={scopes} onChange={event => setScopes(event.target.value)} placeholder="read:items, write:items" /><small>Separate scopes with commas.</small></label><details><summary>Advanced tool policies</summary><div className="stack-sm"><p className="info-note">These policies are saved as configuration. Enforcement is still under development.</p><JsonEditor label="Tool policies" value={advanced} onChange={setAdvanced} rows={12} /></div></details></div>}
    {tab === "Schema" && <div className="stack"><div><h3 className="section-heading">Input schema</h3><CodeBlock value={pretty(tool.input_schema)} onCopy={() => void copy(pretty(tool.input_schema))} /></div><div><h3 className="section-heading">Output schema</h3><CodeBlock value={pretty(tool.output_schema)} onCopy={() => void copy(pretty(tool.output_schema))} /></div><div><h3 className="section-heading">Backend target</h3><CodeBlock value={pretty(tool.backend_target)} /></div></div>}
    {tab === "Test" && <div className="stack"><div className="info-note">Testing executes a real request against your source using the configured credentials. Review the input before running a tool that changes data.</div><JsonEditor label="Request input" value={input} onChange={setInput} /><div className="actions"><Button onClick={() => void test()} disabled={!!busy}><Play size={14} />{busy === "test" ? "Running…" : "Run test"}</Button><Button variant="outline" onClick={() => void copy(input)}><Copy size={14} />Copy input</Button>{elapsed > 0 && <span className="muted">{elapsed.toLocaleString()} ms</span>}</div>{result !== undefined && <div><h3 className="section-heading">Response</h3><CodeBlock value={pretty(result)} onCopy={() => void copy(pretty(result))} /></div>}</div>}
    <div className="dialog-actions"><Button variant="outline" disabled={!!busy} onClick={() => void close()}>Close</Button><Button disabled={!!busy || !dirty} onClick={() => void save()}><Save size={14} />{busy === "save" ? "Saving…" : "Save changes"}</Button></div>
  </Dialog>;
}
