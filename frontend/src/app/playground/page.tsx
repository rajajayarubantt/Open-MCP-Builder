"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Copy, Download, MessageSquare, Plus, RotateCcw, Send, Server } from "lucide-react";
import { api, readJson } from "@/lib/api";
import { errorMessage, type Conversation, type Message } from "@/lib/types";
import { AppLink, useWorkspace } from "@/components/workspace-provider";
import { Button } from "@/components/ui/button";
import { Badge, CodeBlock, EmptyState, ErrorBanner, IconButton, Loading, PageHeader } from "@/components/ui/workbench";

const blank: Conversation = { messages: [], input: "" };
const prompts = ["What tools do you have?", "Show me an example of what you can do.", "Which tools only read data?"];

/** Renders fenced code as code blocks and everything else as plain text. No HTML injection. */
function MessageText({ content, onCopy }: { content: string; onCopy: (text: string) => void }) {
  return <div className="message-text">{content.split(/```[^\n`]*\n([\s\S]*?)(?:```|$)/g).map((part, index) => {
    if (!part.trim()) return null;
    if (index % 2 === 0) return <span key={index}>{part.trim()}</span>;
    const code = part.replace(/\n$/, "");
    return <CodeBlock key={index} value={code} onCopy={() => onCopy(code)} />;
  })}</div>;
}

function Playground() {
  const params = useSearchParams();
  const { summary, loading, error, refresh, confirm, copy, conversations, setConversations } = useWorkspace();
  const [picked, setPicked] = useState(params.get("server") || "");
  const end = useRef<HTMLDivElement>(null);
  const servers = summary?.servers || [];
  const isRunning = (id: string) => !!summary?.running_servers[id];
  const selected = servers.find(item => item.id === picked) || servers.find(item => isRunning(item.id));
  const id = selected?.id || "";
  const running = !!id && isRunning(id);
  const chat = conversations[id] || blank;

  // Keep the first automatic choice, so a runtime change never switches conversations silently.
  useEffect(() => { if (id && id !== picked) Promise.resolve().then(() => setPicked(id)); }, [id, picked]);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [chat.messages.length, chat.pending, chat.error]);

  const update = (key: string, change: (current: Conversation) => Conversation) =>
    setConversations(all => ({ ...all, [key]: change(all[key] || blank) }));

  const deliver = async (key: string, history: Message[], content: string) => {
    update(key, current => ({ ...current, messages: [...history, { role: "user", content }], pending: true, error: "", retry: undefined }));
    try {
      const data = await readJson<{ response: string | null }>(await api.playgroundChat({ server_id: key, message: content, history }));
      update(key, current => ({ ...current, pending: false, messages: [...current.messages, { role: "assistant", content: data.response || "(The agent returned an empty response.)" }] }));
    } catch (error) {
      update(key, current => ({ ...current, pending: false, error: errorMessage(error), retry: content }));
    }
  };
  // A failed message stays visible until it is retried or replaced, and is never sent twice.
  const delivered = () => chat.retry !== undefined ? chat.messages.slice(0, -1) : chat.messages;
  const send = () => {
    const content = chat.input.trim();
    if (!content || !running || chat.pending) return;
    const history = delivered();
    update(id, current => ({ ...current, input: "" }));
    void deliver(id, history, content);
  };
  const retry = () => { if (chat.retry !== undefined && running && !chat.pending) void deliver(id, delivered(), chat.retry); };
  const newChat = async () => {
    if (chat.messages.length && !await confirm({ title: "Start a new chat?", description: "This conversation will be cleared. Download it first if you want to keep it.", accept: "Clear chat", destructive: true })) return;
    update(id, () => blank);
  };
  const download = () => {
    if (!selected) return;
    const text = [`# ${selected.name} — Playground transcript`, ...chat.messages.map(message => `## ${message.role === "user" ? "You" : "Agent"}\n\n${message.content}`)].join("\n\n");
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    const link = document.createElement("a");
    link.href = url; link.download = `${selected.name.replace(/[^a-zA-Z0-9_-]/g, "_")}_chat.md`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return <div className="page chat-page">
    <PageHeader eyebrow="PUT YOUR TOOLS TO WORK" title="Playground" description="Talk to an agent connected to one of your running servers." actions={<><Button variant="outline" disabled={!chat.messages.length} onClick={download}><Download size={14} />Transcript</Button><Button variant="outline" disabled={!chat.messages.length || chat.pending} onClick={() => void newChat()}><Plus size={15} />New chat</Button></>} />
    {error && !summary && <ErrorBanner message={error} retry={() => void refresh()} />}
    <section className="panel chat-layout">
      <div className="chat-serverbar">
        <div className="actions"><Server size={16} className="muted" /><select aria-label="Target server" value={id} onChange={event => setPicked(event.target.value)}><option value="" disabled>Select a server…</option>{servers.map(item => <option key={item.id} value={item.id}>{item.name} ({isRunning(item.id) ? "Running" : "Stopped"})</option>)}</select></div>
        {selected && <div className="actions"><Badge tone={running ? "green" : "neutral"}>{running ? "Running" : "Stopped"}</Badge>{!running && <Button size="sm" variant="outline" asChild><AppLink href={`/mcp-servers/?server=${encodeURIComponent(id)}`}>Start this server</AppLink></Button>}</div>}
      </div>
      <div className="chat-messages" role="log" aria-label="Conversation">
        {loading && !summary ? <Loading label="Checking your servers…" /> : !chat.messages.length ? <EmptyState icon={<MessageSquare size={24} />} title={running ? "What would you like to try?" : "Start a server to begin."} description={running ? "The agent can call this server’s tools to answer. Calls run against your real source." : "Start one of your servers from MCP Servers, then choose it above."}>
          {running ? <div className="chat-prompts">{prompts.map(prompt => <Button key={prompt} size="sm" variant="outline" onClick={() => update(id, current => ({ ...current, input: prompt }))}>{prompt}</Button>)}</div> : <Button asChild><AppLink href="/mcp-servers/">Open MCP Servers</AppLink></Button>}
        </EmptyState> : chat.messages.map((message, index) => <article className={`chat-message ${message.role}`} key={index}>
          <div className="message-avatar" aria-hidden="true">{message.role === "user" ? "You" : "AI"}</div>
          <div className="message-content"><div className="message-heading"><strong>{message.role === "user" ? "You" : "Agent"}</strong><IconButton label="Copy message" onClick={() => void copy(message.content)}><Copy size={13} /></IconButton></div><MessageText content={message.content} onCopy={text => void copy(text)} /></div>
        </article>)}
        {chat.pending && <Loading label="Waiting for the agent…" />}
        <div ref={end} />
      </div>
      <div className="chat-composer">
        {chat.error && <div className="error-banner" role="alert"><span>{chat.error}</span><Button size="sm" variant="outline" disabled={!running || chat.pending} onClick={retry}><RotateCcw size={13} />Retry</Button></div>}
        <div className="composer-input">
          <textarea aria-label="Message" rows={2} value={chat.input} disabled={!running} placeholder={running ? "Ask a question…" : "Choose a running server to chat"} onChange={event => update(id, current => ({ ...current, input: event.target.value }))} onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(); } }} />
          <Button disabled={!running || chat.pending || !chat.input.trim()} onClick={send}><Send size={14} />Send</Button>
        </div>
        <div className="composer-caption"><span>Chats stay in memory and are cleared when you reload.</span><span>Enter to send · Shift + Enter for a new line</span></div>
      </div>
    </section>
  </div>;
}
export default function PlaygroundPage() { return <Suspense fallback={<Loading />}><Playground /></Suspense>; }
