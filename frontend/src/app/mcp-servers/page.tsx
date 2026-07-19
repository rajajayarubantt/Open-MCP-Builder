"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";

export default function MCPServersPage() {
  const [servers, setServers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedServer, setSelectedServer] = useState<any>(null);
  const [selectedTool, setSelectedTool] = useState<any>(null);
  const [savingTool, setSavingTool] = useState(false);
  const [editingServerAuth, setEditingServerAuth] = useState<any>(null);
  const [savingServerAuth, setSavingServerAuth] = useState(false);

  // Sandbox State
  const [testModalOpen, setTestModalOpen] = useState(false);
  const [testingTool, setTestingTool] = useState<any>(null);
  const [testInputPayload, setTestInputPayload] = useState("{}");
  const [testResult, setTestResult] = useState<any>(null);
  const [isTesting, setIsTesting] = useState(false);

  // Runtime State
  const [runningServers, setRunningServers] = useState<Record<string, any>>({});
  const [startingServer, setStartingServer] = useState<string | null>(null);
  const [showConfigFor, setShowConfigFor] = useState<string | null>(null);

  useEffect(() => {
    fetchServers();
    
    // Poll for status of running servers
    const interval = setInterval(async () => {
      const activeIds = Object.keys(runningServers);
      for (const id of activeIds) {
        try {
          const res = await fetch(`http://localhost:8000/api/v1/mcp-runtime/${id}/status`);
          if (res.ok) {
            const data = await res.json();
            if (data.status === "stopped") {
              setRunningServers(prev => {
                const next = {...prev};
                delete next[id];
                return next;
              });
            }
          }
        } catch (e) {}
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [runningServers]);

  const fetchServers = async () => {
    setLoading(true);
    try {
      const res = await fetch("http://localhost:8000/api/v1/mcp_servers/");
      if (res.ok) {
        const data = await res.json();
        setServers(data);
      }
    } catch (e) {
      console.error("Failed to fetch MCP servers", e);
    }
    setLoading(false);
  };

  const fetchServerDetails = async (id: string) => {
    try {
      const res = await fetch(`http://localhost:8000/api/v1/mcp_servers/${id}`);
      if (res.ok) {
        const data = await res.json();
        setSelectedServer(data);
      }
    } catch (e) {
      console.error("Failed to fetch server details", e);
    }
  };

  const saveToolConfig = async () => {
    if (!selectedServer || !selectedTool) return;
    setSavingTool(true);
    try {
      const res = await fetch(
        `http://localhost:8000/api/v1/mcp_servers/${selectedServer.id}/tools/${selectedTool.id}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            description: selectedTool.description,
            required_scopes: selectedTool.required_scopes,
            retry_policy:
              typeof selectedTool.retry_policy === "string"
                ? JSON.parse(selectedTool.retry_policy || "{}")
                : selectedTool.retry_policy,
          rate_limit_policy:
              typeof selectedTool.rate_limit_policy === "string"
                ? JSON.parse(selectedTool.rate_limit_policy || "{}")
                : selectedTool.rate_limit_policy,
          enabled: selectedTool.enabled,
          middlewares: selectedTool.middlewares,
          access_control: selectedTool.access_control,
        }),
        },
      );
      if (res.ok) {
        alert("Tool Configuration Updated Successfully!");
        fetchServerDetails(selectedServer.id);
        setSelectedTool(null);
      } else {
        alert("Failed to update tool");
      }
    } catch (e) {
      console.error(e);
      alert("Error updating tool");
    }
    setSavingTool(false);
  };

  const saveServerAuth = async () => {
    if (!editingServerAuth) return;
    setSavingServerAuth(true);
    try {
      const res = await fetch(
        `http://localhost:8000/api/v1/mcp_servers/${editingServerAuth.id}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            auth_mode: editingServerAuth.auth_mode,
            auth_config: editingServerAuth.auth_config,
            middlewares: editingServerAuth.middlewares,
            access_control: editingServerAuth.access_control,
            client_auth: editingServerAuth.client_auth,
            data_masking: editingServerAuth.data_masking,
          }),
        },
      );
      if (res.ok) {
        alert("Server Authentication Updated Successfully!");
        fetchServers();
        if (selectedServer && selectedServer.id === editingServerAuth.id) {
          fetchServerDetails(editingServerAuth.id);
        }
        setEditingServerAuth(null);
      } else {
        alert("Failed to update server authentication");
      }
    } catch (e) {
      console.error(e);
      alert("Error updating server authentication");
    }
    setSavingServerAuth(false);
  };

  const runSandboxTest = async () => {
    if (!testingTool || !selectedServer) return;
    setIsTesting(true);
    setTestResult(null);
    try {
      const payloadObj = JSON.parse(testInputPayload);
      const res = await fetch("http://localhost:8000/api/v1/connectors/test-tool", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tool: testingTool,
          input_data: payloadObj,
          auth_mode: selectedServer.auth_mode,
          auth_config: selectedServer.auth_config,
          source_config: selectedServer.source_config,
          source_type: selectedServer.source_type,
        }),
      });
      const data = await res.json();
      setTestResult({ status: res.status, data });
    } catch (e: any) {
      setTestResult({ status: 500, error: e.message });
    }
    setIsTesting(false);
  };

  const startServer = async (server: any) => {
    setStartingServer(server.id);
    try {
      const res = await fetch(`http://localhost:8000/api/v1/mcp-runtime/${server.id}/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_type: server.source_type,
          source_config: typeof server.source_config === "string" ? JSON.parse(server.source_config || "{}") : server.source_config,
          auth_mode: server.auth_mode,
          auth_config: typeof server.auth_config === "string" ? JSON.parse(server.auth_config || "{}") : server.auth_config,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setRunningServers((prev) => ({ ...prev, [server.id]: data }));
        setShowConfigFor(server.id);
      } else {
        alert("Failed to start server");
      }
    } catch (e) {
      console.error(e);
      alert("Error starting server");
    }
    setStartingServer(null);
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
      <header>
        <h2 className="text-3xl font-bold">MCP Servers</h2>
        <p className="text-zinc-400 mt-2">
          Manage your deployed Enterprise MCP Servers and configured tools.
        </p>
      </header>

      {loading ? (
        <div className="text-center p-12 text-zinc-400">Loading Servers...</div>
      ) : servers.length === 0 ? (
        <div className="text-center p-12 border border-white/10 rounded-xl bg-black/40">
          <h3 className="text-xl font-semibold mb-2">No MCP Servers Found</h3>
          <p className="text-zinc-400 mb-6">
            You haven't created any MCP servers yet.
          </p>
          <Button
            onClick={() => (window.location.href = "/connectors")}
            className="bg-indigo-600 hover:bg-indigo-700"
          >
            Go to Connector Studio
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {servers.map((server) => (
            <div
              key={server.id}
              className="p-6 rounded-xl border border-white/10 bg-black/40 hover:bg-white/5 transition-all flex justify-between items-center group"
            >
              <div>
                <h3 className="text-xl font-semibold text-indigo-300">
                  {server.name}
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Source:{" "}
                  <span className="uppercase">{server.source_type}</span>
                </p>
                <p className="text-xs text-zinc-500 mt-1">
                  Created: {new Date(server.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  onClick={() =>
                    setEditingServerAuth({
                      ...server,
                      auth_config:
                        typeof server.auth_config === "string"
                          ? JSON.parse(server.auth_config || "{}")
                          : server.auth_config || {},
                    })
                  }
                  variant="outline"
                  className="border-amber-500/50 text-amber-400 hover:bg-amber-500/10"
                >
                  Edit Server Auth
                </Button>
                <Button
                  onClick={() => fetchServerDetails(server.id)}
                  variant="outline"
                  className="border-indigo-500/50 text-indigo-400 hover:bg-indigo-500/10"
                >
                  View & Edit Tools
                </Button>
                <Button
                  onClick={() => window.location.href = `http://localhost:8000/api/v1/mcp_servers/${server.id}/export`}
                  variant="outline"
                  className="border-blue-500/50 text-blue-400 hover:bg-blue-500/10"
                >
                  <svg className="w-4 h-4 mr-2 inline" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
                  Export Zip
                </Button>
                {runningServers[server.id] ? (
                  <Button
                    onClick={() => setShowConfigFor(server.id)}
                    variant="outline"
                    className="border-green-500/50 text-green-400 hover:bg-green-500/10"
                  >
                    Running (View Config)
                  </Button>
                ) : (
                  <Button
                    onClick={() => startServer(server)}
                    disabled={startingServer === server.id}
                    className="bg-green-600 hover:bg-green-700"
                  >
                    {startingServer === server.id ? "Starting..." : "▶ Start Server"}
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedServer && (
        <div className="fixed inset-0 z-40 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in">
          <div className="bg-zinc-950 border border-white/10 rounded-xl max-w-5xl w-full max-h-[90vh] overflow-hidden flex flex-col shadow-2xl">
            <div className="p-6 border-b border-white/10 flex justify-between items-start bg-black">
              <div>
                <h3 className="text-xl font-bold text-white">
                  {selectedServer.name} - Tools
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Manage the tools exposed by this server.
                </p>
              </div>
              <Button
                variant="ghost"
                className="h-8 w-8 p-0 text-white hover:text-white/80"
                onClick={() => setSelectedServer(null)}
              >
                X
              </Button>
            </div>

            <div className="p-6 overflow-y-auto flex-1 grid grid-cols-1 md:grid-cols-2 gap-4 bg-black/40">
              {selectedServer.tools?.map((t: any) => (
                <div
                  key={t.id}
                  className="p-4 rounded-lg border border-white/10 bg-black/60 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex justify-between items-start">
                      <h4 className="font-medium text-indigo-300">{t.name}</h4>
                      <span
                        className={`text-xs px-2 py-1 rounded-full ${t.risk_level === "read" ? "bg-green-500/20 text-green-400" : "bg-orange-500/20 text-orange-400"}`}
                      >
                        {t.risk_level}
                      </span>
                    </div>
                    <p className="text-sm text-zinc-400 mt-2 line-clamp-2">
                      {t.description}
                    </p>
                    <div className="mt-3 flex gap-2">
                      <span
                        className={`text-xs px-2 py-1 rounded border border-white/10 ${t.enabled ? "bg-green-500/10 text-green-400" : "bg-red-500/10 text-red-400"}`}
                      >
                        {t.enabled ? "Enabled" : "Disabled"}
                      </span>
                      {t.middlewares?.length > 0 && (
                        <span className="text-xs bg-indigo-500/10 text-indigo-400 px-2 py-1 rounded border border-indigo-500/20">
                          {t.middlewares.length} Middlewares
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex justify-between items-center mt-4">
                    <Button
                      onClick={() => setSelectedTool({ ...t })}
                      variant="ghost"
                      className="text-xs text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10 h-auto py-1 px-2"
                    >
                      Edit Policy &rarr;
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setTestingTool(t);
                        setTestInputPayload("{}");
                        setTestResult(null);
                        setTestModalOpen(true);
                      }}
                      className="border-green-500/50 text-green-400 hover:bg-green-500/10 text-xs h-auto py-1 px-2"
                    >
                      ▶ Sandbox Test
                    </Button>
                  </div>
                </div>
              ))}
              {(!selectedServer.tools || selectedServer.tools.length === 0) && (
                <div className="col-span-2 text-center text-zinc-500 p-8">
                  No tools found for this server.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {selectedTool && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in">
          <div className="bg-zinc-950 border border-white/10 rounded-xl max-w-2xl w-full flex flex-col shadow-2xl">
            <div className="p-6 border-b border-white/10 flex justify-between items-start bg-black">
              <div>
                <h3 className="text-xl font-bold text-white">
                  Edit Policy: {selectedTool.name}
                </h3>
              </div>
              <Button
                variant="ghost"
                className="h-8 w-8 p-0 text-white hover:text-white/80"
                onClick={() => setSelectedTool(null)}
              >
                X
              </Button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6 max-h-[70vh]">
              <div>
                <h4 className="text-sm font-semibold text-zinc-300 mb-2">
                  Description
                </h4>
                <textarea
                  value={selectedTool.description}
                  onChange={(e) =>
                    setSelectedTool({
                      ...selectedTool,
                      description: e.target.value,
                    })
                  }
                  className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-indigo-500 h-24"
                />
              </div>
              <div>
                <div className="flex justify-between items-center mb-2">
                  <h4 className="text-sm font-semibold text-zinc-300">
                    Tool Middlewares
                  </h4>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      setSelectedTool({
                        ...selectedTool,
                        middlewares: [
                          ...(selectedTool.middlewares || []),
                          {
                            type: "add_header",
                            config: { key: "", value: "" },
                          },
                        ],
                      })
                    }
                    className="h-6 text-xs text-indigo-400 hover:bg-indigo-500/10"
                  >
                    + Add
                  </Button>
                </div>
                <div className="space-y-2">
                  {(selectedTool.middlewares || []).map(
                    (m: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex gap-2 items-center bg-black/30 p-2 rounded border border-white/5"
                      >
                        <select
                          value={m.type}
                          onChange={(e) => {
                            const newM = [...(selectedTool.middlewares || [])];
                            newM[idx].type = e.target.value;
                            setSelectedTool({
                              ...selectedTool,
                              middlewares: newM,
                            });
                          }}
                          className="bg-black border border-white/10 rounded px-1 py-1 text-xs"
                        >
                          <option value="add_header">Header</option>
                          <option value="add_query_param">Query</option>
                          <option value="transform_body">Body</option>
                        </select>
                        <input
                          type="text"
                          placeholder="Key"
                          value={m.config.key || ""}
                          onChange={(e) => {
                            const newM = [...(selectedTool.middlewares || [])];
                            newM[idx].config.key = e.target.value;
                            setSelectedTool({
                              ...selectedTool,
                              middlewares: newM,
                            });
                          }}
                          className="w-16 bg-black border border-white/10 rounded px-2 py-1 text-xs"
                        />
                        <input
                          type="text"
                          placeholder="Value/Script"
                          value={m.config.value || m.config.script || ""}
                          onChange={(e) => {
                            const newM = [...(selectedTool.middlewares || [])];
                            if (m.type === "transform_body")
                              newM[idx].config.script = e.target.value;
                            else newM[idx].config.value = e.target.value;
                            setSelectedTool({
                              ...selectedTool,
                              middlewares: newM,
                            });
                          }}
                          className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-xs"
                        />
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            const newM = [...(selectedTool.middlewares || [])];
                            newM.splice(idx, 1);
                            setSelectedTool({
                              ...selectedTool,
                              middlewares: newM,
                            });
                          }}
                          className="text-red-400 hover:bg-red-500/20 px-1 py-0 h-6"
                        >
                          X
                        </Button>
                      </div>
                    ),
                  )}
                  {!(selectedTool.middlewares?.length > 0) && (
                    <p className="text-xs text-zinc-500 italic">
                      No middlewares for this tool.
                    </p>
                  )}
                </div>
              </div>

                <div>
                  <h4 className="text-sm font-semibold text-zinc-300 mb-2">
                    Required Scopes (OAuth)
                  </h4>
                  <input
                    type="text"
                    value={
                      Array.isArray(selectedTool.required_scopes)
                        ? selectedTool.required_scopes.join(", ")
                        : (selectedTool.required_scopes || "")
                    }
                    onChange={(e) =>
                      setSelectedTool({
                        ...selectedTool,
                        required_scopes: e.target.value
                          .split(",")
                          .map((s: string) => s.trim())
                          .filter(Boolean),
                      })
                    }
                    className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-indigo-500"
                    placeholder="read:users, write:data"
                  />
                </div>
                
                <div className="pt-4 border-t border-white/10 space-y-4">
                  <div>
                    <h4 className="text-sm font-semibold text-blue-400 mb-2">
                      Allowed Roles (RBAC)
                    </h4>
                    <input
                      type="text"
                      value={(selectedTool.access_control?.allowed_roles || []).join(", ")}
                      onChange={(e) =>
                        setSelectedTool({
                          ...selectedTool,
                          access_control: {
                            ...(selectedTool.access_control || {}),
                            allowed_roles: e.target.value
                              .split(",")
                              .map((s: string) => s.trim())
                              .filter(Boolean),
                          }
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-blue-500"
                      placeholder="admin, finance_manager"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <h4 className="text-sm font-semibold text-blue-400">
                        ABAC / TBAC Rules
                      </h4>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          setSelectedTool({
                            ...selectedTool,
                            access_control: {
                              ...(selectedTool.access_control || {}),
                              abac_rules: [
                                ...(selectedTool.access_control?.abac_rules || []),
                                { attribute: "", operator: "==", value: "" },
                              ],
                            }
                          })
                        }
                        className="h-6 text-xs text-blue-400 hover:bg-blue-500/10"
                      >
                        + Add Rule
                      </Button>
                    </div>
                    <div className="space-y-2">
                      {(selectedTool.access_control?.abac_rules || []).map(
                        (rule: any, idx: number) => (
                          <div
                            key={idx}
                            className="flex gap-2 items-center bg-black/30 p-2 rounded border border-white/5"
                          >
                            <input
                              type="text"
                              placeholder="Attribute (e.g. payload.amount)"
                              value={rule.attribute || ""}
                              onChange={(e) => {
                                const newRules = [...selectedTool.access_control.abac_rules];
                                newRules[idx].attribute = e.target.value;
                                setSelectedTool({ ...selectedTool, access_control: { ...selectedTool.access_control, abac_rules: newRules } });
                              }}
                              className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-xs"
                            />
                            <select
                              value={rule.operator || "=="}
                              onChange={(e) => {
                                const newRules = [...selectedTool.access_control.abac_rules];
                                newRules[idx].operator = e.target.value;
                                setSelectedTool({ ...selectedTool, access_control: { ...selectedTool.access_control, abac_rules: newRules } });
                              }}
                              className="bg-black border border-white/10 rounded px-1 py-1 text-xs"
                            >
                              <option value="==">==</option>
                              <option value="!=">!=</option>
                              <option value=">">&gt;</option>
                              <option value="<">&lt;</option>
                              <option value=">=">&gt;=</option>
                              <option value="<=">&lt;=</option>
                              <option value="in">IN</option>
                            </select>
                            <input
                              type="text"
                              placeholder="Value"
                              value={rule.value || ""}
                              onChange={(e) => {
                                const newRules = [...selectedTool.access_control.abac_rules];
                                newRules[idx].value = e.target.value;
                                setSelectedTool({ ...selectedTool, access_control: { ...selectedTool.access_control, abac_rules: newRules } });
                              }}
                              className="w-1/3 bg-black border border-white/10 rounded px-2 py-1 text-xs"
                            />
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                const newRules = [...selectedTool.access_control.abac_rules];
                                newRules.splice(idx, 1);
                                setSelectedTool({ ...selectedTool, access_control: { ...selectedTool.access_control, abac_rules: newRules } });
                              }}
                              className="text-red-400 hover:bg-red-500/20 px-1 py-0 h-6"
                            >
                              X
                            </Button>
                          </div>
                        ),
                      )}
                      {!(selectedTool.access_control?.abac_rules?.length > 0) && (
                        <p className="text-xs text-zinc-500 italic">
                          No dynamic rules for this tool.
                        </p>
                      )}
                    </div>
                  </div>
                </div>

              <div className="grid grid-cols-2 gap-6">
                <div>
                  <h4 className="text-sm font-semibold text-zinc-300 mb-2">
                    Retry Policy
                  </h4>
                  <div className="space-y-3">
                    <div>
                      <label className="block text-xs text-zinc-400 mb-1">Max Retries</label>
                      <input
                        type="number"
                        value={selectedTool.retry_policy?.max_retries || ""}
                        onChange={(e) =>
                          setSelectedTool({
                            ...selectedTool,
                            retry_policy: { ...(selectedTool.retry_policy || {}), max_retries: parseInt(e.target.value) || undefined },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-2 text-sm focus:outline-none focus:border-indigo-500"
                        placeholder="e.g. 3"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-zinc-400 mb-1">Backoff MS</label>
                      <input
                        type="number"
                        value={selectedTool.retry_policy?.backoff_ms || ""}
                        onChange={(e) =>
                          setSelectedTool({
                            ...selectedTool,
                            retry_policy: { ...(selectedTool.retry_policy || {}), backoff_ms: parseInt(e.target.value) || undefined },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-2 text-sm focus:outline-none focus:border-indigo-500"
                        placeholder="e.g. 1000"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <h4 className="text-sm font-semibold text-zinc-300 mb-2">
                    Rate Limit Policy
                  </h4>
                  <div className="space-y-3">
                    <div>
                      <label className="block text-xs text-zinc-400 mb-1">Requests Per Minute</label>
                      <input
                        type="number"
                        value={selectedTool.rate_limit_policy?.requests_per_minute || ""}
                        onChange={(e) =>
                          setSelectedTool({
                            ...selectedTool,
                            rate_limit_policy: { ...(selectedTool.rate_limit_policy || {}), requests_per_minute: parseInt(e.target.value) || undefined },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-2 text-sm focus:outline-none focus:border-indigo-500"
                        placeholder="e.g. 60"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-zinc-400 mb-1">Burst</label>
                      <input
                        type="number"
                        value={selectedTool.rate_limit_policy?.burst || ""}
                        onChange={(e) =>
                          setSelectedTool({
                            ...selectedTool,
                            rate_limit_policy: { ...(selectedTool.rate_limit_policy || {}), burst: parseInt(e.target.value) || undefined },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-2 text-sm focus:outline-none focus:border-indigo-500"
                        placeholder="e.g. 10"
                      />
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="enabled_edit"
                  checked={selectedTool.enabled !== false}
                  onChange={(e) =>
                    setSelectedTool({
                      ...selectedTool,
                      enabled: e.target.checked,
                    })
                  }
                  className="w-4 h-4 rounded border-white/10 bg-black"
                />
                <label
                  htmlFor="enabled_edit"
                  className="text-sm font-semibold text-zinc-300"
                >
                  Tool Enabled
                </label>
              </div>
            </div>

            <div className="p-4 border-t border-white/10 bg-black flex justify-end gap-4">
              <Button
                variant="ghost"
                onClick={() => setSelectedTool(null)}
                disabled={savingTool}
              >
                Cancel
              </Button>
              <Button
                className="bg-indigo-600 hover:bg-indigo-700"
                onClick={saveToolConfig}
                disabled={savingTool}
              >
                {savingTool ? "Saving..." : "Save Policy"}
              </Button>
            </div>
          </div>
        </div>
      )}

      {editingServerAuth && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in">
          <div className="bg-zinc-950 border border-white/10 rounded-xl max-w-2xl w-full flex flex-col shadow-2xl">
            <div className="p-6 border-b border-white/10 flex justify-between items-start bg-black">
              <div>
                <h3 className="text-xl font-bold text-white">
                  Edit Server Auth: {editingServerAuth.name}
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Configure global authentication for this MCP Server.
                </p>
              </div>
              <Button
                variant="ghost"
                className="h-8 w-8 p-0 text-white hover:text-white/80"
                onClick={() => setEditingServerAuth(null)}
              >
                X
              </Button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6 max-h-[70vh]">
              <div>
                <h4 className="text-sm font-semibold text-zinc-300 mb-2">
                  Auth Mode
                </h4>
                <select
                  value={editingServerAuth.auth_mode || "none"}
                  onChange={(e) =>
                    setEditingServerAuth({
                      ...editingServerAuth,
                      auth_mode: e.target.value,
                      auth_config: {},
                    })
                  }
                  className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-indigo-500"
                >
                  <option value="none">None</option>
                  <option value="basic">Basic Auth</option>
                  <option value="bearer">Bearer Token</option>
                  <option value="api_key">API Key</option>
                  <option value="oauth2">OAuth2</option>
                  <option value="precall">Pre-call API (Dynamic Login)</option>
                </select>
              </div>

              {editingServerAuth.auth_mode === "basic" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Username
                    </label>
                    <input
                      type="text"
                      value={editingServerAuth.auth_config?.username || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            username: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Password
                    </label>
                    <input
                      type="password"
                      value={editingServerAuth.auth_config?.password || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            password: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                </div>
              )}
              {editingServerAuth.auth_mode === "bearer" && (
                <div>
                  <label className="block text-sm text-zinc-300 mb-1">
                    Token
                  </label>
                  <input
                    type="password"
                    value={editingServerAuth.auth_config?.token || ""}
                    onChange={(e) =>
                      setEditingServerAuth({
                        ...editingServerAuth,
                        auth_config: {
                          ...editingServerAuth.auth_config,
                          token: e.target.value,
                        },
                      })
                    }
                    className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                  />
                </div>
              )}
              {editingServerAuth.auth_mode === "api_key" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Header Name (e.g. X-Api-Key)
                    </label>
                    <input
                      type="text"
                      value={editingServerAuth.auth_config?.header_name || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            header_name: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      API Key Value
                    </label>
                    <input
                      type="password"
                      value={editingServerAuth.auth_config?.api_key || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            api_key: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                </div>
              )}
              {editingServerAuth.auth_mode === "oauth2" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Token URL
                    </label>
                    <input
                      type="text"
                      value={editingServerAuth.auth_config?.token_url || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            token_url: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Client ID
                    </label>
                    <input
                      type="text"
                      value={editingServerAuth.auth_config?.client_id || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            client_id: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Client Secret
                    </label>
                    <input
                      type="password"
                      value={editingServerAuth.auth_config?.client_secret || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            client_secret: e.target.value,
                          },
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                    />
                  </div>
                </div>
              )}
              {editingServerAuth.auth_mode === "precall" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm text-zinc-300 mb-1">
                        Auth URL (Pre-call API)
                      </label>
                      <input
                        type="text"
                        value={editingServerAuth.auth_config?.auth_url || ""}
                        onChange={(e) =>
                          setEditingServerAuth({
                            ...editingServerAuth,
                            auth_config: {
                              ...editingServerAuth.auth_config,
                              auth_url: e.target.value,
                            },
                          })
                        }
                        placeholder="https://api.example.com/login"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-sm text-zinc-300 mb-1">
                        Method
                      </label>
                      <select
                        value={editingServerAuth.auth_config?.method || "POST"}
                        onChange={(e) =>
                          setEditingServerAuth({
                            ...editingServerAuth,
                            auth_config: {
                              ...editingServerAuth.auth_config,
                              method: e.target.value,
                            },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                      >
                        <option value="POST">POST</option>
                        <option value="GET">GET</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-300 mb-1">
                      Payload Template (JSON)
                    </label>
                    <textarea
                      value={editingServerAuth.auth_config?.payload || ""}
                      onChange={(e) =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          auth_config: {
                            ...editingServerAuth.auth_config,
                            payload: e.target.value,
                          },
                        })
                      }
                      placeholder='{"username": "admin", "password": "123"}'
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm h-24 font-mono"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm text-zinc-300 mb-1">
                        Token JSONPath Extraction
                      </label>
                      <input
                        type="text"
                        value={editingServerAuth.auth_config?.token_path || ""}
                        onChange={(e) =>
                          setEditingServerAuth({
                            ...editingServerAuth,
                            auth_config: {
                              ...editingServerAuth.auth_config,
                              token_path: e.target.value,
                            },
                          })
                        }
                        placeholder="$.access_token"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-sm text-zinc-300 mb-1">
                        Inject As
                      </label>
                      <select
                        value={
                          editingServerAuth.auth_config?.inject_as || "Bearer"
                        }
                        onChange={(e) =>
                          setEditingServerAuth({
                            ...editingServerAuth,
                            auth_config: {
                              ...editingServerAuth.auth_config,
                              inject_as: e.target.value,
                            },
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm"
                      >
                        <option value="Bearer">Bearer Token</option>
                        <option value="Header: X-Api-Key">
                          Header: X-Api-Key
                        </option>
                      </select>
                    </div>
                  </div>
                </div>
              )}

              <div className="mt-8 pt-6 border-t border-white/10">
                <div className="flex justify-between items-center mb-4">
                  <div>
                    <h4 className="text-lg font-semibold text-emerald-400">
                      Server Middlewares
                    </h4>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setEditingServerAuth({
                        ...editingServerAuth,
                        middlewares: [
                          ...(editingServerAuth.middlewares || []),
                          {
                            type: "add_header",
                            config: { key: "", value: "" },
                          },
                        ],
                      })
                    }
                    className="border-emerald-500/50 text-emerald-400 hover:bg-emerald-500/10"
                  >
                    + Add Middleware
                  </Button>
                </div>
                {(editingServerAuth.middlewares || []).length > 0 ? (
                  <div className="space-y-3">
                    {editingServerAuth.middlewares.map(
                      (m: any, idx: number) => (
                        <div
                          key={idx}
                          className="flex gap-4 items-center bg-black/30 p-3 rounded border border-white/5"
                        >
                          <select
                            value={m.type}
                            onChange={(e) => {
                              const newM = [...editingServerAuth.middlewares];
                              newM[idx].type = e.target.value;
                              setEditingServerAuth({
                                ...editingServerAuth,
                                middlewares: newM,
                              });
                            }}
                            className="bg-black border border-white/10 rounded px-2 py-1 text-sm"
                          >
                            <option value="add_header">Add Header</option>
                            <option value="add_query_param">
                              Add Query Param
                            </option>
                            <option value="transform_body">
                              Transform Body
                            </option>
                          </select>
                          {m.type === "transform_body" ? (
                            <input
                              type="text"
                              placeholder="JS Script"
                              value={m.config.script || ""}
                              onChange={(e) => {
                                const newM = [...editingServerAuth.middlewares];
                                newM[idx].config.script = e.target.value;
                                setEditingServerAuth({
                                  ...editingServerAuth,
                                  middlewares: newM,
                                });
                              }}
                              className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-sm font-mono"
                            />
                          ) : (
                            <>
                              <input
                                type="text"
                                placeholder="Key"
                                value={m.config.key || ""}
                                onChange={(e) => {
                                  const newM = [
                                    ...editingServerAuth.middlewares,
                                  ];
                                  newM[idx].config.key = e.target.value;
                                  setEditingServerAuth({
                                    ...editingServerAuth,
                                    middlewares: newM,
                                  });
                                }}
                                className="w-1/3 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                              />
                              <input
                                type="text"
                                placeholder="Value"
                                value={m.config.value || ""}
                                onChange={(e) => {
                                  const newM = [
                                    ...editingServerAuth.middlewares,
                                  ];
                                  newM[idx].config.value = e.target.value;
                                  setEditingServerAuth({
                                    ...editingServerAuth,
                                    middlewares: newM,
                                  });
                                }}
                                className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                              />
                            </>
                          )}
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              const newM = [...editingServerAuth.middlewares];
                              newM.splice(idx, 1);
                              setEditingServerAuth({
                                ...editingServerAuth,
                                middlewares: newM,
                              });
                            }}
                            className="text-red-400 hover:bg-red-500/20 px-2 h-7"
                          >
                            X
                          </Button>
                        </div>
                      ),
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-zinc-500 italic">
                    No global middlewares added.
                  </p>
                )}
              </div>
              
              <div className="mt-8 pt-6 border-t border-white/10">
                <div className="mb-4">
                  <h4 className="text-lg font-semibold text-purple-400">
                    Inbound Client Authentication
                  </h4>
                  <p className="text-xs text-zinc-400">
                    Configure how this MCP Server will verify incoming clients and extract their identity.
                  </p>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-2">Auth Mode</label>
                    <select
                      value={editingServerAuth.client_auth?.mode || "none"}
                      onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { mode: e.target.value, config: {} } })}
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                    >
                      <option value="none">None (Public)</option>
                      <option value="jwt">JWT Validator</option>
                      <option value="api_key">API Key Validation</option>
                    </select>
                  </div>
                </div>
                
                {editingServerAuth.client_auth?.mode === "jwt" && (
                  <div className="mt-4 space-y-4">
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">JWKS URL</label>
                      <input
                        type="text"
                        value={editingServerAuth.client_auth.config.jwks_url || ""}
                        onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { ...editingServerAuth.client_auth, config: { ...editingServerAuth.client_auth.config, jwks_url: e.target.value } } })}
                        placeholder="https://your-idp.com/.well-known/jwks.json"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-semibold text-zinc-300 mb-1">Role JSONPath</label>
                        <input
                          type="text"
                          value={editingServerAuth.client_auth.config.role_path || ""}
                          onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { ...editingServerAuth.client_auth, config: { ...editingServerAuth.client_auth.config, role_path: e.target.value } } })}
                          placeholder="$.realm_access.roles"
                          className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                        />
                      </div>
                      <div>
                        <label className="block text-sm font-semibold text-zinc-300 mb-1">Attribute JSONPath</label>
                        <input
                          type="text"
                          value={editingServerAuth.client_auth.config.attribute_path || ""}
                          onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { ...editingServerAuth.client_auth, config: { ...editingServerAuth.client_auth.config, attribute_path: e.target.value } } })}
                          placeholder="$.user_attributes"
                          className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                        />
                      </div>
                    </div>
                  </div>
                )}

                {editingServerAuth.client_auth?.mode === "api_key" && (
                  <div className="mt-4 space-y-4">
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">Header Name</label>
                      <input
                        type="text"
                        value={editingServerAuth.client_auth.config.header_name || ""}
                        onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { ...editingServerAuth.client_auth, config: { ...editingServerAuth.client_auth.config, header_name: e.target.value } } })}
                        placeholder="X-Client-Api-Key"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">API Key Mapping Endpoint</label>
                      <input
                        type="text"
                        value={editingServerAuth.client_auth.config.key_mapping_api_url || ""}
                        onChange={(e) => setEditingServerAuth({ ...editingServerAuth, client_auth: { ...editingServerAuth.client_auth, config: { ...editingServerAuth.client_auth.config, key_mapping_api_url: e.target.value } } })}
                        placeholder="https://api.internal.com/resolve-key"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="mt-8 pt-6 border-t border-white/10">
                <div className="flex justify-between items-center mb-4">
                  <div>
                    <h4 className="text-lg font-semibold text-red-400">
                      Data Masking (PII) Security Layer
                    </h4>
                    <p className="text-xs text-zinc-400">
                      Define Regex patterns to automatically redact sensitive information from tool responses.
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <label className="flex items-center gap-2 text-sm text-zinc-300">
                      <input
                        type="checkbox"
                        checked={editingServerAuth.data_masking?.enabled || false}
                        onChange={(e) =>
                          setEditingServerAuth({
                            ...editingServerAuth,
                            data_masking: { ...(editingServerAuth.data_masking || {}), enabled: e.target.checked },
                          })
                        }
                        className="rounded border-white/10 bg-black/50"
                      />
                      Enable Layer
                    </label>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setEditingServerAuth({
                          ...editingServerAuth,
                          data_masking: {
                            ...(editingServerAuth.data_masking || {}),
                            rules: [...(editingServerAuth.data_masking?.rules || []), { name: "", regex: "", mask_character: "*", mask_strategy: "full" }],
                          },
                        })
                      }
                      className="border-red-500/50 text-red-400 hover:bg-red-500/10"
                      disabled={!(editingServerAuth.data_masking?.enabled)}
                    >
                      + Add Rule
                    </Button>
                  </div>
                </div>

                {editingServerAuth.data_masking?.enabled ? (
                  (editingServerAuth.data_masking.rules || []).length > 0 ? (
                    <div className="space-y-4">
                      {editingServerAuth.data_masking.rules.map((rule: any, idx: number) => (
                        <div
                          key={idx}
                          className="bg-black/30 p-4 rounded border border-white/5 grid grid-cols-1 md:grid-cols-2 gap-4 relative"
                        >
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              const newRules = [...editingServerAuth.data_masking.rules];
                              newRules.splice(idx, 1);
                              setEditingServerAuth({
                                ...editingServerAuth,
                                data_masking: { ...editingServerAuth.data_masking, rules: newRules },
                              });
                            }}
                            className="absolute top-2 right-2 text-red-400 hover:bg-red-500/20 px-2 h-7"
                          >
                            X
                          </Button>
                          <div>
                            <label className="block text-xs text-zinc-400 mb-1">Rule Name</label>
                            <input
                              type="text"
                              placeholder="e.g. Mask SSN"
                              value={rule.name || ""}
                              onChange={(e) => {
                                const newRules = [...editingServerAuth.data_masking.rules];
                                newRules[idx].name = e.target.value;
                                setEditingServerAuth({
                                  ...editingServerAuth,
                                  data_masking: { ...editingServerAuth.data_masking, rules: newRules },
                                });
                              }}
                              className="w-full bg-black border border-white/10 rounded px-3 py-2 text-sm"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-zinc-400 mb-1">Regex Pattern</label>
                            <input
                              type="text"
                              placeholder="\d{3}-\d{2}-\d{4}"
                              value={rule.regex || ""}
                              onChange={(e) => {
                                const newRules = [...editingServerAuth.data_masking.rules];
                                newRules[idx].regex = e.target.value;
                                setEditingServerAuth({
                                  ...editingServerAuth,
                                  data_masking: { ...editingServerAuth.data_masking, rules: newRules },
                                });
                              }}
                              className="w-full bg-black border border-white/10 rounded px-3 py-2 text-sm font-mono text-purple-400"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-zinc-400 mb-1">Mask Character</label>
                            <input
                              type="text"
                              placeholder="*"
                              maxLength={1}
                              value={rule.mask_character || ""}
                              onChange={(e) => {
                                const newRules = [...editingServerAuth.data_masking.rules];
                                newRules[idx].mask_character = e.target.value;
                                setEditingServerAuth({
                                  ...editingServerAuth,
                                  data_masking: { ...editingServerAuth.data_masking, rules: newRules },
                                });
                              }}
                              className="w-full bg-black border border-white/10 rounded px-3 py-2 text-sm"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-zinc-400 mb-1">Strategy</label>
                            <select
                              value={rule.mask_strategy || "full"}
                              onChange={(e) => {
                                const newRules = [...editingServerAuth.data_masking.rules];
                                newRules[idx].mask_strategy = e.target.value;
                                setEditingServerAuth({
                                  ...editingServerAuth,
                                  data_masking: { ...editingServerAuth.data_masking, rules: newRules },
                                });
                              }}
                              className="w-full bg-black border border-white/10 rounded px-3 py-2 text-sm"
                            >
                              <option value="full">Full Replace (***-**-****)</option>
                              <option value="partial">Partial (123-**-****)</option>
                            </select>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-zinc-500 italic">No masking rules defined.</p>
                  )
                ) : (
                  <p className="text-sm text-zinc-500 italic">Data masking is disabled for this server.</p>
                )}
              </div>

              <div className="mt-8 pt-6 border-t border-white/10">
                <div className="flex justify-between items-center mb-4">
                  <div>
                    <h4 className="text-lg font-semibold text-blue-400">
                      Server Access Control (RBAC)
                    </h4>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setEditingServerAuth({
                        ...editingServerAuth,
                        access_control: {
                          ...(editingServerAuth.access_control || {}),
                          roles: [...(editingServerAuth.access_control?.roles || []), { name: "", description: "" }],
                        }
                      })
                    }
                    className="border-blue-500/50 text-blue-400 hover:bg-blue-500/10"
                  >
                    + Add Role
                  </Button>
                </div>
                {(editingServerAuth.access_control?.roles || []).length > 0 ? (
                  <div className="space-y-3">
                    {editingServerAuth.access_control.roles.map((r: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex gap-4 items-center bg-black/30 p-3 rounded border border-white/5"
                      >
                        <input
                          type="text"
                          placeholder="Role Name (e.g. admin)"
                          value={r.name || ""}
                          onChange={(e) => {
                            const newRoles = [...editingServerAuth.access_control.roles];
                            newRoles[idx].name = e.target.value;
                            setEditingServerAuth({ ...editingServerAuth, access_control: { ...editingServerAuth.access_control, roles: newRoles } });
                          }}
                          className="w-1/3 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                        />
                        <input
                          type="text"
                          placeholder="Description"
                          value={r.description || ""}
                          onChange={(e) => {
                            const newRoles = [...editingServerAuth.access_control.roles];
                            newRoles[idx].description = e.target.value;
                            setEditingServerAuth({ ...editingServerAuth, access_control: { ...editingServerAuth.access_control, roles: newRoles } });
                          }}
                          className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                        />
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            const newRoles = [...editingServerAuth.access_control.roles];
                            newRoles.splice(idx, 1);
                            setEditingServerAuth({ ...editingServerAuth, access_control: { ...editingServerAuth.access_control, roles: newRoles } });
                          }}
                          className="text-red-400 hover:bg-red-500/20 px-2 h-7"
                        >
                          X
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-zinc-500 italic">
                    No roles defined. Tools will be publicly accessible by default unless restricted.
                  </p>
                )}
              </div>
            </div>

            <div className="p-4 border-t border-white/10 bg-black flex justify-end gap-4">
              <Button
                variant="ghost"
                onClick={() => setEditingServerAuth(null)}
                disabled={savingServerAuth}
              >
                Cancel
              </Button>
              <Button
                className="bg-amber-600 hover:bg-amber-700"
                onClick={saveServerAuth}
                disabled={savingServerAuth}
              >
                {savingServerAuth ? "Saving..." : "Save Server Auth"}
              </Button>
            </div>
          </div>
        </div>
      )}
      {/* Sandbox Test Modal */}
      {testModalOpen && testingTool && selectedServer && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-[60] p-4 backdrop-blur-sm">
          <div className="bg-zinc-900 border border-white/10 rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-2xl">
            <div className="flex justify-between items-center mb-6 border-b border-white/10 pb-4">
              <div>
                <h3 className="text-2xl font-bold text-white flex items-center gap-2">
                  <span className="text-green-400">▶ Sandbox:</span> {testingTool.name}
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Test this tool live against the backend system using {selectedServer.name}&apos;s Auth.
                </p>
              </div>
              <Button
                variant="ghost"
                onClick={() => setTestModalOpen(false)}
                className="text-zinc-400 hover:text-white"
              >
                Close
              </Button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Input Section */}
              <div className="space-y-4">
                <div>
                  <h4 className="text-sm font-semibold text-zinc-300 mb-2">Input Schema Reference</h4>
                  <pre className="bg-black/50 border border-white/5 rounded p-3 text-xs text-indigo-300 overflow-x-auto max-h-32">
                    {JSON.stringify(testingTool.input_schema, null, 2)}
                  </pre>
                </div>

                <div>
                  <h4 className="text-sm font-semibold text-zinc-300 mb-2">Test Payload (JSON)</h4>
                  <textarea
                    value={testInputPayload}
                    onChange={(e) => setTestInputPayload(e.target.value)}
                    className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:border-green-500 h-48 font-mono text-zinc-200"
                    placeholder='{"key": "value"}'
                  />
                </div>

                <Button
                  onClick={runSandboxTest}
                  disabled={isTesting}
                  className="w-full bg-green-600 hover:bg-green-700 text-white font-semibold shadow-lg shadow-green-900/20"
                >
                  {isTesting ? "Executing Request..." : "Run Test"}
                </Button>
              </div>

              {/* Output Section */}
              <div className="space-y-4">
                <h4 className="text-sm font-semibold text-zinc-300 mb-2">Live Response</h4>
                {testResult ? (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-1 text-xs font-bold rounded ${testResult.status >= 200 && testResult.status < 300 ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                        HTTP {testResult.status}
                      </span>
                    </div>
                    <pre className="w-full bg-black/50 border border-white/10 rounded-lg p-4 text-xs overflow-auto max-h-[350px] font-mono text-zinc-300 whitespace-pre-wrap">
                      {typeof testResult.data === 'object' 
                        ? JSON.stringify(testResult.data, null, 2) 
                        : (testResult.error || testResult.data)}
                    </pre>
                  </div>
                ) : (
                  <div className="w-full bg-black/20 border border-dashed border-white/10 rounded-lg h-[350px] flex items-center justify-center text-zinc-500 text-sm">
                    Awaiting execution...
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
      {/* Config Modal */}
      {showConfigFor && runningServers[showConfigFor] && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in">
          <div className="bg-zinc-950 border border-white/10 rounded-xl max-w-2xl w-full flex flex-col shadow-2xl">
            <div className="p-6 border-b border-white/10 flex justify-between items-start bg-black">
              <div>
                <h3 className="text-xl font-bold text-green-400 flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                  Server Running!
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Connect your MCP clients using the configuration below.
                </p>
              </div>
              <Button
                variant="ghost"
                className="h-8 w-8 p-0 text-white hover:text-white/80"
                onClick={() => setShowConfigFor(null)}
              >
                X
              </Button>
            </div>
            
            <div className="p-6 space-y-4 bg-black/40">
              <div>
                <h4 className="font-semibold mb-2">Claude Desktop Config</h4>
                <pre className="bg-black/60 p-4 rounded-lg border border-white/10 text-sm overflow-x-auto text-green-300">
{JSON.stringify({
  "mcpServers": {
    [`OpenMCP-${showConfigFor}`]: {
      "command": "python",
      "args": [
        "-m",
        "mcp.client.sse",
        runningServers[showConfigFor].sse_url
      ]
    }
  }
}, null, 2)}
                </pre>
              </div>
              
              <div>
                <h4 className="font-semibold mb-2">Direct SSE URL</h4>
                <div className="bg-black/60 p-3 rounded-lg border border-white/10 text-sm text-indigo-300 flex items-center justify-between">
                  <span>{runningServers[showConfigFor].sse_url}</span>
                  <Button size="sm" variant="outline" onClick={() => navigator.clipboard.writeText(runningServers[showConfigFor].sse_url)}>Copy</Button>
                </div>
              </div>
            </div>
            
            <div className="p-4 border-t border-white/10 flex justify-end gap-2 bg-black rounded-b-xl">
              <Button onClick={() => setShowConfigFor(null)} variant="outline">Close</Button>
              <Button onClick={() => window.location.href = "/playground"} className="bg-indigo-600 hover:bg-indigo-700">Go to Playground</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
