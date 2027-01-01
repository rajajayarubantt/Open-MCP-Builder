"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode, type Dispatch, type SetStateAction } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, AlertCircle, X } from "lucide-react";
import { api, readJson } from "@/lib/api";
import { errorMessage, type Summary, type Conversation } from "@/lib/types";
import { Button } from "./ui/button";
import { Dialog, IconButton } from "./ui/workbench";

type Confirmation = { title: string; description: string; destructive?: boolean; accept?: string };
type Workspace = {
  summary: Summary | null; loading: boolean; error: string; refresh: () => Promise<void>;
  notify: (message: string, kind?: "success" | "error") => void;
  confirm: (options: Confirmation) => Promise<boolean>; copy: (text: string) => Promise<void>;
  dirty: boolean; setDirty: Dispatch<SetStateAction<boolean>>;
  navigate: (href: string, bypass?: boolean) => Promise<boolean>;
  favorites: string[]; toggleFavorite: (id: string) => void;
  conversations: Record<string, Conversation>; setConversations: Dispatch<SetStateAction<Record<string, Conversation>>>;
};
const Context = createContext<Workspace | null>(null);
export function useWorkspace() { const value = useContext(Context); if (!value) throw new Error("Workspace provider missing"); return value; }

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);
  const [favorites, setFavorites] = useState<string[]>([]);
  const [conversations, setConversations] = useState<Record<string, Conversation>>({});
  const [toasts, setToasts] = useState<{ id: number; message: string; kind: string }[]>([]);
  const [confirmation, setConfirmation] = useState<(Confirmation & { resolve: (value: boolean) => void }) | null>(null);
  const request = useRef<AbortController | null>(null);
  const toastCounter = useRef(0);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const notify = useCallback((message: string, kind = "success") => {
    const id = ++toastCounter.current;
    setToasts(items => [...items.slice(-3), { id, message, kind }]);
    timers.current.push(setTimeout(() => setToasts(items => items.filter(item => item.id !== id)), 6000));
  }, []);
  const refresh = useCallback(async () => {
    if (request.current) return;
    const controller = new AbortController(); request.current = controller;
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const data = await readJson<Summary>(await api.summary(controller.signal));
      setSummary(data); setError("");
    } catch (error) { setError(errorMessage(error)); }
    finally { clearTimeout(timeout); request.current = null; setLoading(false); }
  }, []);
  useEffect(() => {
    void refresh();
    const tick = () => { if (document.visibilityState === "visible") void refresh(); };
    const interval = setInterval(tick, 5000);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(interval); document.removeEventListener("visibilitychange", tick); request.current?.abort(); };
  }, [refresh]);
  useEffect(() => {
    Promise.resolve().then(() => { try { const saved: unknown = JSON.parse(localStorage.getItem("omb-favorites") || "[]"); if (Array.isArray(saved)) setFavorites(saved.filter((item): item is string => typeof item === "string")); } catch { /* preferences are optional */ } });
    return () => timers.current.forEach(clearTimeout);
  }, []);
  useEffect(() => {
    if (!dirty) return;
    const handler = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);
  const confirm = useCallback((options: Confirmation) => new Promise<boolean>(resolve => setConfirmation(previous => { previous?.resolve(false); return { ...options, resolve }; })), []);
  const navigate = useCallback(async (href: string, bypass = false) => {
    if (!href.startsWith("/") || href.startsWith("//")) return false;
    if (dirty && !bypass && !(await confirm({ title: "Leave unsaved changes?", description: "Your unsaved edits will be lost. Stay here to finish saving.", accept: "Leave page", destructive: true }))) return false;
    setDirty(false); router.push(href); return true;
  }, [dirty, confirm, router]);
  const copy = useCallback(async (text: string) => { try { await navigator.clipboard.writeText(text); notify("Copied to clipboard"); } catch { notify("Clipboard unavailable. Select and copy the text manually.", "error"); } }, [notify]);
  const toggleFavorite = useCallback((id: string) => setFavorites(current => { const next = current.includes(id) ? current.filter(item => item !== id) : [...current, id]; try { localStorage.setItem("omb-favorites", JSON.stringify(next)); } catch { /* session preference still works */ } return next; }), []);
  const answer = (value: boolean) => { confirmation?.resolve(value); setConfirmation(null); };
  return <Context.Provider value={{ summary, loading, error, refresh, notify, confirm, copy, dirty, setDirty, navigate, favorites, toggleFavorite, conversations, setConversations }}>
    {children}
    <div className="toast-stack" aria-live="polite">{toasts.map(toast => <div className={`toast ${toast.kind}`} key={toast.id}>{toast.kind === "error" ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}<span>{toast.message}</span><IconButton label="Dismiss notification" onClick={() => setToasts(items => items.filter(item => item.id !== toast.id))}><X size={14} /></IconButton></div>)}</div>
    {confirmation && <Dialog open title={confirmation.title} onClose={() => answer(false)}><p>{confirmation.description}</p><div className="dialog-actions"><Button variant="outline" onClick={() => answer(false)} autoFocus>Cancel</Button><Button variant={confirmation.destructive ? "destructive" : "default"} onClick={() => answer(true)}>{confirmation.accept || "Continue"}</Button></div></Dialog>}
  </Context.Provider>;
}

export function AppLink({ href, children, className, ...props }: Omit<React.AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & { href: string }) {
  const { dirty, navigate } = useWorkspace();
  return <Link href={href} className={className} {...props} onNavigate={event => { if (dirty) { event.preventDefault(); void navigate(href); } }} >{children}</Link>;
}
export function useUnsavedChanges(dirty: boolean) {
  const { setDirty } = useWorkspace();
  useEffect(() => { setDirty(dirty); return () => setDirty(false); }, [dirty, setDirty]);
}
