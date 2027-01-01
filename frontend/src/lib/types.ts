export type JsonObject = Record<string, unknown>;
export type Tool = {
  id: string; name: string; description?: string | null; enabled?: boolean;
  risk_level?: string | null; input_schema?: JsonObject | null; output_schema?: JsonObject | null;
  backend_target?: JsonObject | null; required_scopes?: string[] | null;
  retry_policy?: JsonObject | null; rate_limit_policy?: JsonObject | null;
  middlewares?: JsonObject[] | null; access_control?: JsonObject | null;
};
export type Server = {
  id: string; name: string; source_type: string; source_config: JsonObject;
  auth_mode: string; auth_config?: JsonObject | null; tools: Tool[];
  middlewares?: JsonObject[]; access_control?: JsonObject | null;
  client_auth?: JsonObject | null; data_masking?: JsonObject | null;
  created_at?: string;
};
export type Resource = { id: string; name: string; source_type: string; created_at: string; tool_count: number };
export type Runtime = { port: number; sse_url: string };
export type Summary = {
  counts: { connectors: number; tools: number; servers: number; running: number };
  connectors: Resource[]; servers: Resource[]; running_servers: Record<string, Runtime>;
};
export type Message = { role: "user" | "assistant"; content: string };
export type Conversation = { messages: Message[]; input: string; pending?: boolean; error?: string; retry?: string };

export const sourceTypes = ["openapi", "rest", "graphql", "grpc", "soap", "db", "sdk"] as const;
export const sourceLabels: Record<string, string> = { openapi: "OpenAPI", rest: "REST", graphql: "GraphQL", grpc: "gRPC", soap: "SOAP", db: "Database", sdk: "Python SDK" };
export function errorMessage(error: unknown): string { return error instanceof Error ? error.message : "Something went wrong. Please try again."; }
export function jsonObject(text: string): JsonObject {
  const result: unknown = JSON.parse(text);
  if (!result || typeof result !== "object" || Array.isArray(result)) throw new Error("Enter a JSON object, for example {}.");
  return result as JsonObject;
}
export function pretty(value: unknown): string { return JSON.stringify(value ?? {}, null, 2); }
export function dateLabel(value: string): string {
  return new Date(value.endsWith("Z") || /[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}
