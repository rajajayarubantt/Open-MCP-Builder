/**
 * API utility for OpenMCPBuild frontend.
 * Uses relative URLs when served from the same origin as the API.
 */

const API_BASE = '/api/v1';

export async function readJson<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status}). Please check your inputs and try again.`);
  }
  return data as T;
}

export async function apiFetch(endpoint: string, options: RequestInit = {}) {
  const url = `${API_BASE}${endpoint}`;
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });
  return response;
}

export const api = {
  summary: (signal?: AbortSignal) => apiFetch('/dashboard/', { signal, cache: 'no-store' }),
  // Connectors
  createConnector: (data: unknown) => apiFetch('/connectors/', { method: 'POST', body: JSON.stringify(data) }),
  listConnectors: () => apiFetch('/connectors/'),
  discoverTools: (connectorId: string, url: string) => apiFetch(`/connectors/${connectorId}/discover`, { method: 'POST', body: JSON.stringify({ url }) }),
  listConnectorTools: (connectorId: string) => apiFetch(`/connectors/${connectorId}/tools`),
  testTool: (data: unknown) => apiFetch('/connectors/test-tool', { method: 'POST', body: JSON.stringify(data) }),
  aiEnrich: (tools: unknown[]) => apiFetch('/connectors/ai-enrich', { method: 'POST', body: JSON.stringify({ tools }) }),
  deleteConnector: (connectorId: string) => apiFetch(`/connectors/${connectorId}`, { method: 'DELETE' }),

  // MCP Servers
  createMcpServer: (data: unknown) => apiFetch('/mcp_servers/', { method: 'POST', body: JSON.stringify(data) }),
  listMcpServers: () => apiFetch('/mcp_servers/'),
  getMcpServer: (serverId: string) => apiFetch(`/mcp_servers/${serverId}`),
  updateMcpServer: (serverId: string, data: unknown) => apiFetch(`/mcp_servers/${serverId}`, { method: 'PUT', body: JSON.stringify(data) }),
  updateTool: (serverId: string, toolId: string, data: unknown) => apiFetch(`/mcp_servers/${serverId}/tools/${toolId}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteMcpServer: (serverId: string) => apiFetch(`/mcp_servers/${serverId}`, { method: 'DELETE' }),
  exportMcpServer: (serverId: string) => `${API_BASE}/mcp_servers/${serverId}/export`,

  // MCP Runtime
  runMcpServer: (serverId: string, data: unknown) => apiFetch(`/mcp-runtime/${serverId}/run`, { method: 'POST', body: JSON.stringify(data) }),
  getServerStatus: (serverId: string) => apiFetch(`/mcp-runtime/${serverId}/status`),
  stopMcpServer: (serverId: string) => apiFetch(`/mcp-runtime/${serverId}/stop`, { method: 'POST' }),
  listRunningServers: () => apiFetch('/mcp-runtime/'),

  // Playground
  playgroundChat: (data: unknown) => apiFetch('/playground/chat', { method: 'POST', body: JSON.stringify(data) }),
};

export default api;