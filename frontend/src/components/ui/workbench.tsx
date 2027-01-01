"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import { X, Search, Copy, Braces, AlertCircle, LoaderCircle } from "lucide-react";
import { Button } from "./button";

export function Dialog({ open, title, description, children, onClose, wide = false, className = "" }: {
  open: boolean; title: string; description?: string; children: ReactNode; onClose: () => void; wide?: boolean; className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  useEffect(() => {
    const element = ref.current;
    if (open && element && !element.open) element.showModal();
    if (!open && element?.open) element.close();
    return () => { if (element?.open) element.close(); };
  }, [open]);
  return <dialog ref={ref} aria-labelledby={titleId} aria-describedby={description ? descriptionId : undefined}
    className={`dialog ${wide ? "dialog-wide" : ""} ${className}`} onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => { if (event.target === event.currentTarget) { const box = event.currentTarget.getBoundingClientRect(); if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) onClose(); } }}>
    <header className="dialog-header"><div><h2 id={titleId}>{title}</h2>{description && <p id={descriptionId}>{description}</p>}</div><IconButton label="Close dialog" onClick={onClose}><X size={18} /></IconButton></header>
    <div className="dialog-body">{children}</div>
  </dialog>;
}

export function IconButton({ label, children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return <button type="button" className="icon-button" aria-label={label} title={label} {...props}>{children}</button>;
}
export function PageHeader({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description: string; actions?: ReactNode }) {
  return <header className="page-heading"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1><p>{description}</p></div>{actions && <div className="actions">{actions}</div>}</header>;
}
export function EmptyState({ icon, title, description, children }: { icon: ReactNode; title: string; description: string; children?: ReactNode }) {
  return <div className="empty-state"><div className="empty-icon">{icon}</div><h3>{title}</h3><p>{description}</p>{children}</div>;
}
export function ErrorBanner({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="error-banner" role="alert"><AlertCircle size={18} /><span>{message}</span>{retry && <Button variant="outline" size="sm" onClick={retry}>Try again</Button>}</div>;
}
export function Loading({ label = "Loading workspace…" }: { label?: string }) { return <div className="loading" role="status"><LoaderCircle size={19} className="spin" />{label}</div>; }
export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: string }) { return <span className={`badge badge-${tone}`}>{children}</span>; }
export function SearchField({ value, onChange, placeholder = "Search…", label = "Search" }: { value: string; onChange: (value: string) => void; placeholder?: string; label?: string }) {
  return <div className="search-field"><Search size={17} /><input type="search" aria-label={label} value={value} onChange={event => onChange(event.target.value)} placeholder={placeholder} /></div>;
}
export function Tabs({ tabs, value, onChange }: { tabs: string[]; value: string; onChange: (tab: string) => void }) {
  return <div className="tabs" role="group" aria-label="View sections">{tabs.map(tab => <button type="button" key={tab} aria-pressed={value === tab} className={value === tab ? "active" : ""} onClick={() => onChange(tab)}>{tab}</button>)}</div>;
}
export function JsonEditor({ label, value, onChange, rows = 8 }: { label: string; value: string; onChange: (value: string) => void; rows?: number }) {
  let error = "";
  try { JSON.parse(value); } catch { error = "Enter valid JSON before continuing."; }
  const id = useId();
  return <div className="field"><div className="field-top"><label htmlFor={id}>{label}</label><button type="button" className="text-button" disabled={!!error} onClick={() => onChange(JSON.stringify(JSON.parse(value), null, 2))}><Braces size={14} />Format</button></div><textarea id={id} className="code-input" spellCheck={false} rows={rows} value={value} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined} onChange={event => onChange(event.target.value)} />{error && <small id={`${id}-error`} className="field-error">{error}</small>}</div>;
}
export function CodeBlock({ value, onCopy }: { value: string; onCopy?: () => void }) {
  return <div className="code-block">{onCopy && <IconButton label="Copy content" onClick={onCopy}><Copy size={15} /></IconButton>}<pre><code>{value}</code></pre></div>;
}
