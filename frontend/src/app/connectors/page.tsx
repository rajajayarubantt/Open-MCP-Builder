"use client";

import { useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { Button } from "@/components/ui/button";

export default function ConnectorsPage() {
  const [connectors, setConnectors] = useState<any[]>([]);
  const [serverName, setServerName] = useState("New Connector Server");
  const [url, setUrl] = useState("http://localhost:8000/api/v1/openapi.json");
  const [sourceType, setSourceType] = useState("openapi");
  const [useAI, setUseAI] = useState(false);
  const [sourceConfig, setSourceConfig] = useState<any>({ url: "http://localhost:8000/api/v1/openapi.json" });
  const [loading, setLoading] = useState(false);
  const [tools, setTools] = useState<any[]>([]);
  const [selectedTool, setSelectedTool] = useState<any>(null);
  const [serverAuthMode, setServerAuthMode] = useState("none");
  const [serverAuthConfig, setServerAuthConfig] = useState<any>({});
  const [serverMiddlewares, setServerMiddlewares] = useState<any[]>([]);
  const [serverAccessControl, setServerAccessControl] = useState<any>({ roles: [] });
  const [clientAuth, setClientAuth] = useState<any>({ mode: "none", config: {} });
  const [dataMasking, setDataMasking] = useState<any>({ enabled: false, rules: [] });

  // Sandbox State
  const [testModalOpen, setTestModalOpen] = useState(false);
  const [testingTool, setTestingTool] = useState<any>(null);
  const [testInputPayload, setTestInputPayload] = useState("{}");
  const [testResult, setTestResult] = useState<any>(null);
  const [isTesting, setIsTesting] = useState(false);

  const applyBlueprint = (blueprintName: string) => {
    if (blueprintName === "salesforce") {
      setServerName("Salesforce Production Hub");
      setSourceType("rest");
      setSourceConfig({ base_url: "https://{YOUR_DOMAIN}.my.salesforce.com/services/data/v58.0" });
      setUrl("https://{YOUR_DOMAIN}.my.salesforce.com/services/data/v58.0");
      setServerAuthMode("oauth2");
      setServerAuthConfig({
        client_id: "",
        client_secret: "",
        authorization_url: "https://login.salesforce.com/services/oauth2/authorize",
        token_url: "https://login.salesforce.com/services/oauth2/token",
        grant_type: "authorization_code"
      });
      setTools([
        {
          id: uuidv4(),
          name: "get_account",
          description: "Fetch a Salesforce Account by ID",
          input_schema: { type: "object", properties: { account_id: { type: "string" } }, required: ["account_id"] },
          output_schema: { type: "object" },
          risk_level: "read",
          backend_target: { method: "GET", path: "/sobjects/Account/{{account_id}}" },
          required_scopes: ["api"],
          retry_policy: { max_retries: 3, backoff_ms: 1000 },
          rate_limit_policy: { requests_per_minute: 100, burst: 10 },
          enabled: true,
          middlewares: [],
          access_control: { allowed_roles: ["sales", "admin"], abac_rules: [] }
        }
      ]);
    } else if (blueprintName === "github") {
      setServerName("GitHub Enterprise Connector");
      setSourceType("rest");
      setSourceConfig({ base_url: "https://api.github.com" });
      setUrl("https://api.github.com");
      setServerAuthMode("bearer");
      setServerAuthConfig({ token: "" });
      setTools([
        {
          id: uuidv4(),
          name: "create_issue",
          description: "Create a new issue in a GitHub repository",
          input_schema: { type: "object", properties: { owner: { type: "string" }, repo: { type: "string" }, title: { type: "string" }, body: { type: "string" } }, required: ["owner", "repo", "title"] },
          output_schema: { type: "object" },
          risk_level: "write",
          backend_target: { method: "POST", path: "/repos/{{owner}}/{{repo}}/issues" },
          required_scopes: ["repo"],
          retry_policy: { max_retries: 2, backoff_ms: 500 },
          rate_limit_policy: { requests_per_minute: 30, burst: 5 },
          enabled: true,
          middlewares: [],
          access_control: { allowed_roles: ["developer", "admin"], abac_rules: [] }
        }
      ]);
    }
  };

  // We skip actual fetch in MVP if backend isn't running, but code is ready
  const discover = async () => {
    setLoading(true);
    try {
      // Step 1: Create connector
      const res = await fetch("http://localhost:8000/api/v1/connectors/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: serverName,
          source_type: sourceType,
          source_config: sourceConfig,
        }),
      });
      const conn = await res.json();
      setConnectors([...connectors, conn]);

      // Step 2: Standard Discovery
      await fetch(
        `http://localhost:8000/api/v1/connectors/${conn.id}/discover`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url }),
        },
      );

      // Step 3: Fetch tools
      const toolsRes = await fetch(
        `http://localhost:8000/api/v1/connectors/${conn.id}/tools`,
      );
      let toolsData = await toolsRes.json();

      // Step 4: AI Enrichment
      if (useAI) {
        try {
          const aiRes = await fetch("http://localhost:8000/api/v1/connectors/ai-enrich", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ tools: toolsData })
          });
          const aiData = await aiRes.json();
          if (aiRes.ok && aiData.tools) {
            toolsData = aiData.tools;
          } else {
            console.error("AI Enrichment failed, falling back to standard descriptions", aiData);
          }
        } catch (e) {
          console.error("AI Enrichment network error", e);
        }
      }

      setTools(toolsData);
    } catch (e) {
      console.error(e);
      // Fallback for visual demo if backend is offline
      setTools([
        {
          id: "1",
          name: "exampleTool",
          description: "Demo tool for " + sourceType,
          risk_level: "read",
          input_schema: {
            type: "object",
            properties: { param: { type: "string" } },
          },
          output_schema: {
            type: "object",
            properties: { result: { type: "string" } },
          },
          backend_target: { method: "GET", path: "/example" },
        },
      ]);
    }
    setLoading(false);
  };

  const runSandboxTest = async () => {
    if (!testingTool) return;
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
          auth_mode: serverAuthMode,
          auth_config: serverAuthConfig,
          source_config: { url },
          source_type: sourceType,
        }),
      });
      const data = await res.json();
      setTestResult(data);
    } catch (e: any) {
      setTestResult({ status: 500, error: e.message });
    }
    setIsTesting(false);
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
      <header className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold">Connector Studio</h2>
          <p className="text-zinc-400 mt-2">
            Import enterprise systems and generate MCP tools.
          </p>
        </div>
        <div className="flex items-center gap-4">
          <select 
            className="bg-indigo-900/40 text-indigo-200 border border-indigo-500/30 rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            onChange={(e) => {
              if (e.target.value) applyBlueprint(e.target.value);
              e.target.value = "";
            }}
          >
            <option value="">🚀 Import from Blueprint...</option>
            <option value="salesforce">Salesforce CRM</option>
            <option value="github">GitHub Enterprise</option>
          </select>
        </div>
      </header>

      <section className="p-6 rounded-xl border border-white/10 bg-white/5 backdrop-blur-sm space-y-4">
        <h3 className="text-xl font-semibold">New Connector</h3>
        <div className="flex gap-4 mb-4">
          <input
            type="text"
            value={serverName}
            onChange={(e) => setServerName(e.target.value)}
            className="flex-1 bg-black/50 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-bold"
            placeholder="Server Name"
          />
        </div>
        <div className="flex gap-4">
          <select
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value)}
            className="bg-black/50 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="openapi">OpenAPI</option>
            <option value="graphql">GraphQL</option>
            <option value="grpc">gRPC</option>
            <option value="soap">SOAP</option>
            <option value="db">Database</option>
            <option value="sdk">SDK</option>
            <option value="rest">Manual REST</option>
          </select>
          <input
            type="text"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="flex-1 bg-black/50 border border-white/10 rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder={
              sourceType === "db"
                ? "Database connection string"
                : sourceType === "sdk"
                  ? "Python module name"
                  : "URL or endpoint"
            }
          />
          <Button
            onClick={discover}
            disabled={loading}
            className="bg-indigo-600 hover:bg-indigo-700"
          >
            {loading ? "Discovering..." : "Run Discovery"}
          </Button>
        </div>
        <div className="flex items-center gap-4 mt-2">
          <label className="flex items-center gap-2 text-sm text-zinc-300">
            <input
              type="checkbox"
              checked={useAI}
              onChange={(e) => setUseAI(e.target.value === "true" || e.target.checked)}
              className="rounded border-white/10 bg-black/50"
            />
            <span className="bg-gradient-to-r from-blue-400 to-purple-400 text-transparent bg-clip-text font-bold">✨ Use AI to Enrich Descriptions</span>
          </label>
        </div>
      </section>

      {tools.length > 0 && (
        <section className="space-y-6 relative border-t border-white/10 pt-6">
          <div className="bg-black/40 border border-white/10 p-6 rounded-xl space-y-4">
            <h3 className="text-xl font-semibold text-indigo-300">
              Server Authentication Configuration
            </h3>
            <p className="text-sm text-zinc-400">
              Configure how the MCP Server will authenticate to the backend
              system.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label className="block text-sm font-semibold text-zinc-300 mb-2">
                  Auth Mode
                </label>
                <select
                  value={serverAuthMode}
                  onChange={(e) => {
                    setServerAuthMode(e.target.value);
                    setServerAuthConfig({});
                  }}
                  className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="none">None</option>
                  <option value="basic">Basic Auth</option>
                  <option value="bearer">Bearer Token</option>
                  <option value="api_key">API Key</option>
                  <option value="oauth2">OAuth2</option>
                  <option value="precall">Pre-call API (Dynamic Login)</option>
                </select>
              </div>

              {serverAuthMode === "basic" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Username
                    </label>
                    <input
                      type="text"
                      value={serverAuthConfig.username || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          username: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Password
                    </label>
                    <input
                      type="password"
                      value={serverAuthConfig.password || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          password: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                </div>
              )}
              {serverAuthMode === "bearer" && (
                <div>
                  <label className="block text-sm font-semibold text-zinc-300 mb-1">
                    Token
                  </label>
                  <input
                    type="password"
                    value={serverAuthConfig.token || ""}
                    onChange={(e) =>
                      setServerAuthConfig({
                        ...serverAuthConfig,
                        token: e.target.value,
                      })
                    }
                    className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              )}
              {serverAuthMode === "api_key" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Header Name (e.g. X-Api-Key)
                    </label>
                    <input
                      type="text"
                      value={serverAuthConfig.header_name || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          header_name: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      API Key Value
                    </label>
                    <input
                      type="password"
                      value={serverAuthConfig.api_key || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          api_key: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                </div>
              )}
              {serverAuthMode === "oauth2" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Token URL
                    </label>
                    <input
                      type="text"
                      value={serverAuthConfig.token_url || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          token_url: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Client ID
                    </label>
                    <input
                      type="text"
                      value={serverAuthConfig.client_id || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          client_id: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Client Secret
                    </label>
                    <input
                      type="password"
                      value={serverAuthConfig.client_secret || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          client_secret: e.target.value,
                        })
                      }
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                </div>
              )}
              {serverAuthMode === "precall" && (
                <div className="space-y-4 col-span-1 md:col-span-2">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">
                        Auth URL (Pre-call API)
                      </label>
                      <input
                        type="text"
                        value={serverAuthConfig.auth_url || ""}
                        onChange={(e) =>
                          setServerAuthConfig({
                            ...serverAuthConfig,
                            auth_url: e.target.value,
                          })
                        }
                        placeholder="https://api.example.com/login"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">
                        Method
                      </label>
                      <select
                        value={serverAuthConfig.method || "POST"}
                        onChange={(e) =>
                          setServerAuthConfig({
                            ...serverAuthConfig,
                            method: e.target.value,
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value="POST">POST</option>
                        <option value="GET">GET</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">
                      Payload Template (JSON)
                    </label>
                    <textarea
                      value={serverAuthConfig.payload || ""}
                      onChange={(e) =>
                        setServerAuthConfig({
                          ...serverAuthConfig,
                          payload: e.target.value,
                        })
                      }
                      placeholder='{"username": "admin", "password": "123"}'
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 h-24 font-mono"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">
                        Token JSONPath Extraction
                      </label>
                      <input
                        type="text"
                        value={serverAuthConfig.token_path || ""}
                        onChange={(e) =>
                          setServerAuthConfig({
                            ...serverAuthConfig,
                            token_path: e.target.value,
                          })
                        }
                        placeholder="$.access_token"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">
                        Inject As
                      </label>
                      <select
                        value={serverAuthConfig.inject_as || "Bearer"}
                        onChange={(e) =>
                          setServerAuthConfig({
                            ...serverAuthConfig,
                            inject_as: e.target.value,
                          })
                        }
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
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
            </div>

            <div className="mt-8 pt-6 border-t border-white/10">
              <div className="flex justify-between items-center mb-4">
                <div>
                  <h4 className="text-lg font-semibold text-emerald-400">
                    Server Middlewares (Global)
                  </h4>
                  <p className="text-xs text-zinc-400">
                    These run before every tool execution.
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setServerMiddlewares([
                      ...serverMiddlewares,
                      { type: "add_header", config: { key: "", value: "" } },
                    ])
                  }
                  className="border-emerald-500/50 text-emerald-400 hover:bg-emerald-500/10"
                >
                  + Add Middleware
                </Button>
              </div>
              {serverMiddlewares.length > 0 ? (
                <div className="space-y-3">
                  {serverMiddlewares.map((m, idx) => (
                    <div
                      key={idx}
                      className="flex gap-4 items-center bg-black/30 p-3 rounded border border-white/5"
                    >
                      <select
                        value={m.type}
                        onChange={(e) => {
                          const newM = [...serverMiddlewares];
                          newM[idx].type = e.target.value;
                          setServerMiddlewares(newM);
                        }}
                        className="bg-black border border-white/10 rounded px-2 py-1 text-sm"
                      >
                        <option value="add_header">Add Header</option>
                        <option value="add_query_param">Add Query Param</option>
                        <option value="transform_body">Transform Body</option>
                      </select>
                      {m.type === "transform_body" ? (
                        <input
                          type="text"
                          placeholder="JS Script (return modified payload)"
                          value={m.config.script || ""}
                          onChange={(e) => {
                            const newM = [...serverMiddlewares];
                            newM[idx].config.script = e.target.value;
                            setServerMiddlewares(newM);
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
                              const newM = [...serverMiddlewares];
                              newM[idx].config.key = e.target.value;
                              setServerMiddlewares(newM);
                            }}
                            className="w-1/3 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                          />
                          <input
                            type="text"
                            placeholder="Value"
                            value={m.config.value || ""}
                            onChange={(e) => {
                              const newM = [...serverMiddlewares];
                              newM[idx].config.value = e.target.value;
                              setServerMiddlewares(newM);
                            }}
                            className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                          />
                        </>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          setServerMiddlewares(
                            serverMiddlewares.filter((_, i) => i !== idx),
                          )
                        }
                        className="text-red-400 hover:bg-red-500/20 px-2 h-7"
                      >
                        X
                      </Button>
                    </div>
                  ))}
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
                  Configure how this MCP Server will verify incoming clients (e.g., users, chatbots) and extract their identity to enforce RBAC/ABAC rules.
                </p>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-sm font-semibold text-zinc-300 mb-2">Auth Mode</label>
                  <select
                    value={clientAuth.mode}
                    onChange={(e) => setClientAuth({ mode: e.target.value, config: {} })}
                    className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                  >
                    <option value="none">None (Public)</option>
                    <option value="jwt">JWT Validator</option>
                    <option value="api_key">API Key Validation</option>
                  </select>
                </div>
              </div>
              
              {clientAuth.mode === "jwt" && (
                <div className="mt-4 space-y-4">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">JWKS URL</label>
                    <input
                      type="text"
                      value={clientAuth.config.jwks_url || ""}
                      onChange={(e) => setClientAuth({ ...clientAuth, config: { ...clientAuth.config, jwks_url: e.target.value } })}
                      placeholder="https://your-idp.com/.well-known/jwks.json"
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">Role JSONPath</label>
                      <input
                        type="text"
                        value={clientAuth.config.role_path || ""}
                        onChange={(e) => setClientAuth({ ...clientAuth, config: { ...clientAuth.config, role_path: e.target.value } })}
                        placeholder="$.realm_access.roles"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-zinc-300 mb-1">Attribute JSONPath</label>
                      <input
                        type="text"
                        value={clientAuth.config.attribute_path || ""}
                        onChange={(e) => setClientAuth({ ...clientAuth, config: { ...clientAuth.config, attribute_path: e.target.value } })}
                        placeholder="$.user_attributes"
                        className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                      />
                    </div>
                  </div>
                </div>
              )}

              {clientAuth.mode === "api_key" && (
                <div className="mt-4 space-y-4">
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">Header Name</label>
                    <input
                      type="text"
                      value={clientAuth.config.header_name || ""}
                      onChange={(e) => setClientAuth({ ...clientAuth, config: { ...clientAuth.config, header_name: e.target.value } })}
                      placeholder="X-Client-Api-Key"
                      className="w-full bg-black/50 border border-white/10 rounded-lg p-3 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-zinc-300 mb-1">API Key Mapping Endpoint</label>
                    <input
                      type="text"
                      value={clientAuth.config.key_mapping_api_url || ""}
                      onChange={(e) => setClientAuth({ ...clientAuth, config: { ...clientAuth.config, key_mapping_api_url: e.target.value } })}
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
                      checked={dataMasking.enabled}
                      onChange={(e) => setDataMasking({ ...dataMasking, enabled: e.target.checked })}
                      className="rounded border-white/10 bg-black/50"
                    />
                    Enable Layer
                  </label>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setDataMasking({
                        ...dataMasking,
                        rules: [...(dataMasking.rules || []), { name: "", regex: "", mask_character: "*", mask_strategy: "full" }],
                      })
                    }
                    className="border-red-500/50 text-red-400 hover:bg-red-500/10"
                    disabled={!dataMasking.enabled}
                  >
                    + Add Rule
                  </Button>
                </div>
              </div>

              {dataMasking.enabled ? (
                (dataMasking.rules || []).length > 0 ? (
                  <div className="space-y-4">
                    {dataMasking.rules.map((rule: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-black/30 p-4 rounded border border-white/5 grid grid-cols-1 md:grid-cols-2 gap-4 relative"
                      >
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            const newRules = [...dataMasking.rules];
                            newRules.splice(idx, 1);
                            setDataMasking({ ...dataMasking, rules: newRules });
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
                              const newRules = [...dataMasking.rules];
                              newRules[idx].name = e.target.value;
                              setDataMasking({ ...dataMasking, rules: newRules });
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
                              const newRules = [...dataMasking.rules];
                              newRules[idx].regex = e.target.value;
                              setDataMasking({ ...dataMasking, rules: newRules });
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
                              const newRules = [...dataMasking.rules];
                              newRules[idx].mask_character = e.target.value;
                              setDataMasking({ ...dataMasking, rules: newRules });
                            }}
                            className="w-full bg-black border border-white/10 rounded px-3 py-2 text-sm"
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-zinc-400 mb-1">Strategy</label>
                          <select
                            value={rule.mask_strategy || "full"}
                            onChange={(e) => {
                              const newRules = [...dataMasking.rules];
                              newRules[idx].mask_strategy = e.target.value;
                              setDataMasking({ ...dataMasking, rules: newRules });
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
                  <p className="text-xs text-zinc-400">
                    Define roles that can be used to restrict access to specific tools.
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setServerAccessControl({
                      ...serverAccessControl,
                      roles: [...(serverAccessControl.roles || []), { name: "", description: "" }],
                    })
                  }
                  className="border-blue-500/50 text-blue-400 hover:bg-blue-500/10"
                >
                  + Add Role
                </Button>
              </div>
              {(serverAccessControl.roles || []).length > 0 ? (
                <div className="space-y-3">
                  {serverAccessControl.roles.map((r: any, idx: number) => (
                    <div
                      key={idx}
                      className="flex gap-4 items-center bg-black/30 p-3 rounded border border-white/5"
                    >
                      <input
                        type="text"
                        placeholder="Role Name (e.g. admin)"
                        value={r.name || ""}
                        onChange={(e) => {
                          const newRoles = [...serverAccessControl.roles];
                          newRoles[idx].name = e.target.value;
                          setServerAccessControl({ ...serverAccessControl, roles: newRoles });
                        }}
                        className="w-1/3 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                      />
                      <input
                        type="text"
                        placeholder="Description"
                        value={r.description || ""}
                        onChange={(e) => {
                          const newRoles = [...serverAccessControl.roles];
                          newRoles[idx].description = e.target.value;
                          setServerAccessControl({ ...serverAccessControl, roles: newRoles });
                        }}
                        className="flex-1 bg-black border border-white/10 rounded px-2 py-1 text-sm"
                      />
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          const newRoles = [...serverAccessControl.roles];
                          newRoles.splice(idx, 1);
                          setServerAccessControl({ ...serverAccessControl, roles: newRoles });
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

          <div className="flex justify-between items-center">
            <h3 className="text-xl font-semibold">Generated Tools</h3>
            <Button
              onClick={async () => {
                const res = await fetch(
                  "http://localhost:8000/api/v1/mcp_servers/",
                  {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      name: `MCP Server - ${sourceType}`,
                      source_type: sourceType,
                      source_config: { url },
                      auth_mode: serverAuthMode,
                      auth_config: serverAuthConfig,
                      middlewares: serverMiddlewares,
                      access_control: serverAccessControl,
                      client_auth: clientAuth,
                      data_masking: dataMasking,
                      tools: tools,
                    }),
                  },
                );
                if (res.ok) {
                  alert("MCP Server Created Successfully!");
                  window.location.href = "/mcp-servers";
                } else {
                  alert("Error creating server");
                }
              }}
              className="bg-green-600 hover:bg-green-700 font-bold px-8 py-6 text-lg"
            >
              Create MCP Server
            </Button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {tools.map((t) => (
              <div
                key={t.id}
                className="p-4 rounded-lg border border-white/10 bg-black/40 hover:bg-white/5 transition-all group flex flex-col justify-between"
              >
                <div className="flex justify-between items-start">
                  <div>
                    <h4 className="font-medium text-indigo-300 group-hover:text-indigo-200 transition-colors">
                      {t.name}
                    </h4>
                    <p className="text-sm text-zinc-400 mt-1">
                      {t.description}
                    </p>
                  </div>
                  <span
                    className={`text-xs px-2 py-1 rounded-full ${t.risk_level === "read" ? "bg-green-500/20 text-green-400" : "bg-orange-500/20 text-orange-400"}`}
                  >
                    {t.risk_level}
                  </span>
                </div>
                <div className="flex justify-between mt-4">
                  <span className="text-xs text-zinc-500">
                    {t.enabled !== false ? "Enabled" : "Disabled"}
                  </span>
                  <Button
                    onClick={() => setSelectedTool({ ...t })}
                    variant="ghost"
                    className="self-start text-xs text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10 h-auto py-1 px-2"
                  >
                    Configure &rarr;
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {selectedTool && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in">
          <div className="bg-zinc-950 border border-white/10 rounded-xl max-w-4xl w-full max-h-[90vh] overflow-hidden flex flex-col shadow-2xl">
            <div className="p-6 border-b border-white/10 flex justify-between items-start bg-black">
              <div>
                <h3 className="text-xl font-bold text-white">
                  Configure: {selectedTool.name}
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

            <div className="p-6 overflow-y-auto space-y-6 flex-1 grid grid-cols-2 gap-8">
              <div className="space-y-6 border-r border-white/10 pr-6">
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
                              const newM = [
                                ...(selectedTool.middlewares || []),
                              ];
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
                              const newM = [
                                ...(selectedTool.middlewares || []),
                              ];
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
                              const newM = [
                                ...(selectedTool.middlewares || []),
                              ];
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
                              const newM = [
                                ...(selectedTool.middlewares || []),
                              ];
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
                    value={(selectedTool.required_scopes || []).join(", ")}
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
                    placeholder="e.g. read:users, write:data"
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
                    id="enabled"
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
                    htmlFor="enabled"
                    className="text-sm font-semibold text-zinc-300"
                  >
                    Tool Enabled
                  </label>
                </div>
              </div>

              <div className="space-y-6">
                <div>
                  <h4 className="text-sm font-semibold text-indigo-400 mb-2 uppercase tracking-wider">
                    Input Schema
                  </h4>
                  <pre className="bg-black/50 p-4 rounded-lg border border-white/5 text-xs text-zinc-300 overflow-x-auto whitespace-pre-wrap max-h-48">
                    {JSON.stringify(selectedTool.input_schema, null, 2)}
                  </pre>
                </div>
                {selectedTool.output_schema && (
                  <div>
                    <h4 className="text-sm font-semibold text-emerald-400 mb-2 uppercase tracking-wider">
                      Output Schema
                    </h4>
                    <pre className="bg-black/50 p-4 rounded-lg border border-white/5 text-xs text-zinc-300 overflow-x-auto whitespace-pre-wrap max-h-48">
                      {JSON.stringify(selectedTool.output_schema, null, 2)}
                    </pre>
                  </div>
                )}
                <div>
                  <h4 className="text-sm font-semibold text-purple-400 mb-2 uppercase tracking-wider">
                    Backend Target
                  </h4>
                  <pre className="bg-black/50 p-4 rounded-lg border border-white/5 text-xs text-zinc-300 overflow-x-auto whitespace-pre-wrap max-h-32">
                    {JSON.stringify(selectedTool.backend_target, null, 2)}
                  </pre>
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-white/10 bg-black flex justify-end gap-4">
              <Button variant="ghost" onClick={() => setSelectedTool(null)}>
                Cancel
              </Button>
              <Button
                className="bg-indigo-600 hover:bg-indigo-700"
                onClick={() => {
                  const updatedTools = tools.map((t) =>
                    t.id === selectedTool.id ? selectedTool : t,
                  );
                  setTools(updatedTools);
                  setSelectedTool(null);
                }}
              >
                Save Configuration
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Sandbox Test Modal */}
      {testModalOpen && testingTool && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4 backdrop-blur-sm">
          <div className="bg-zinc-900 border border-white/10 rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-2xl">
            <div className="flex justify-between items-center mb-6 border-b border-white/10 pb-4">
              <div>
                <h3 className="text-2xl font-bold text-white flex items-center gap-2">
                  <span className="text-green-400">▶ Sandbox:</span> {testingTool.name}
                </h3>
                <p className="text-sm text-zinc-400 mt-1">
                  Test this tool live against the backend system.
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
                    <pre className="w-full bg-black/50 border border-white/10 rounded-lg p-4 text-xs overflow-auto max-h-[350px] font-mono text-zinc-300">
                      {JSON.stringify(testResult.data || testResult.error, null, 2)}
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
    </div>
  );
}
