"use client";

import type { JsonObject } from "@/lib/types";
import { JsonEditor } from "./ui/workbench";

const authFields: Record<string, [string, string, boolean?][]> = {
  none: [], basic: [["username", "Username"], ["password", "Password", true]],
  bearer: [["token", "Bearer token", true]], api_key: [["header_name", "Header name"], ["api_key", "API key", true]],
  oauth2: [["token_url", "Token URL"], ["client_id", "Client ID"], ["client_secret", "Client secret", true], ["scope", "Scope"], ["grant_type", "Grant type"]],
  precall: [["url", "Login endpoint"], ["method", "HTTP method"], ["token_path", "Token response path"]],
};
export function AuthenticationForm({ mode, config, onModeChange, onChange }: { mode: string; config: JsonObject; onModeChange: (value: string) => void; onChange: (value: JsonObject) => void }) {
  return <div className="stack"><label className="field">Authentication method<select value={mode} onChange={event => onModeChange(event.target.value)}>{Object.entries({ none: "No authentication", basic: "Basic authentication", bearer: "Bearer token", api_key: "API key", oauth2: "OAuth 2.0", precall: "Pre-call login" }).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label><div className="form-grid">{(authFields[mode] || []).map(([key, label, secret]) => <label className="field" key={key}>{label}<input type={secret ? "password" : "text"} autoComplete="off" value={typeof config[key] === "string" ? config[key] as string : ""} onChange={event => onChange({ ...config, [key]: event.target.value })} /></label>)}</div>{mode === "none" && <p className="muted">Requests to your source will not include authentication credentials.</p>}{["oauth2", "precall"].includes(mode) && <div className="info-note">These settings can be saved. Dynamic login and OAuth execution support still depends on the backend adapter.</div>}</div>;
}
export type PolicyDraft = { middlewares: string; access_control: string; client_auth: string; data_masking: string };
export function PolicyFields({ value, onChange }: { value: PolicyDraft; onChange: (value: PolicyDraft) => void }) {
  return <div className="stack"><div className="info-note"><strong>Advanced configuration</strong><br />Policy settings are stored with the server. Runtime enforcement of access control, client authentication, masking, and middleware is still under development.</div><div className="policy-fields">{Object.entries({ middlewares: "Middleware pipeline (array)", access_control: "Access control", client_auth: "Client authentication", data_masking: "Data masking" }).map(([key, label]) => <JsonEditor key={key} label={label} value={value[key as keyof PolicyDraft]} onChange={text => onChange({ ...value, [key]: text })} rows={7} />)}</div></div>;
}
export function parsePolicies(value: PolicyDraft) {
  const result = Object.fromEntries(Object.entries(value).map(([key, text]) => [key, JSON.parse(text)]));
  if (!Array.isArray(result.middlewares)) throw new Error("Middleware pipeline must be a JSON array.");
  for (const key of ["access_control", "client_auth", "data_masking"]) if (!result[key] || typeof result[key] !== "object" || Array.isArray(result[key])) throw new Error(`${key.replaceAll("_", " ")} must be a JSON object.`);
  return result;
}
