"use client";

import { useEffect, useRef, useState } from "react";
import { readSse, type ChatMessage } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";

interface Bubble {
  key: string;
  role: "user" | "assistant";
  content: string;
  agent?: { name: string; avatar: string } | null;
  meta?: string;
  status: "ok" | "error" | "interrupted" | "streaming";
  note?: string;
}

const usd = (n: number) => `${n.toLocaleString("fr-FR", { maximumFractionDigits: 4 })} $`;

function fromMessage(m: ChatMessage): Bubble {
  return {
    key: m.id,
    role: m.role,
    content: m.status === "error" && m.error_code ? errorMessage(m.error_code) : m.content,
    agent: m.agent,
    meta: m.role === "assistant" && m.model && m.status === "ok" ? t("assistant.cost", { model: m.model, cost: usd(m.cost_usd) }) : undefined,
    status: m.status,
    note: m.status === "interrupted" ? t("assistant.interrupted") : undefined,
  };
}

export function Chat({ conversationId, initial }: { conversationId: string; initial: ChatMessage[] }) {
  const [bubbles, setBubbles] = useState<Bubble[]>(() => initial.map(fromMessage));
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [bubbles]);

  const patchLast = (fn: (b: Bubble) => Bubble) => setBubbles((list) => [...list.slice(0, -1), fn(list[list.length - 1]!)]);

  async function send() {
    const content = text.trim();
    if (!content || busy) return;
    setText("");
    setError(null);
    setBusy(true);
    setStatus(t("assistant.choosing"));
    const id = `local-${Date.now()}`;
    setBubbles((list) => [...list, { key: `${id}-u`, role: "user", content, status: "ok" }]);
    const controller = new AbortController();
    abort.current = controller;
    try {
      const r = await fetch(`/assistant/${conversationId}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content }),
        signal: controller.signal,
      });
      if (r.status === 401) {
        window.location.href = `/session/refresh?next=${encodeURIComponent(`/assistant/${conversationId}`)}`;
        return;
      }
      if (!r.ok || !r.body) {
        const body = (await r.json().catch(() => ({}))) as { code?: string };
        setBubbles((list) => list.slice(0, -1));
        setText(content);
        setError(errorMessage(body.code));
        return;
      }
      setBubbles((list) => [...list, { key: `${id}-a`, role: "assistant", content: "", status: "streaming" }]);
      for await (const ev of readSse(r.body)) {
        if (ev.event === "agent") {
          patchLast((b) => ({ ...b, agent: { name: ev.data.name, avatar: ev.data.avatar } }));
          setStatus(t("assistant.thinking", { agent: ev.data.name }));
        } else if (ev.event === "tool") {
          setStatus(t(ev.data.name === "consulter_agenda" ? "assistant.readingCalendar" : "assistant.readingMail"));
        } else if (ev.event === "delta") {
          patchLast((b) => ({ ...b, content: b.content + ev.data.text }));
        } else if (ev.event === "fallback") {
          patchLast((b) => ({ ...b, note: t("assistant.fallback", { model: ev.data.to }) }));
        } else if (ev.event === "done") {
          patchLast((b) => ({ ...b, status: "ok", meta: t("assistant.cost", { model: ev.data.served_model || ev.data.model, cost: usd(ev.data.cost_usd) }) }));
        } else if (ev.event === "error") {
          patchLast((b) => ({ ...b, status: "error", content: b.content || errorMessage(ev.data.code) }));
        }
      }
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        patchLast((b) => (b.role === "assistant" ? { ...b, status: "interrupted", note: t("assistant.interrupted") } : b));
      } else {
        setError(errorMessage("network"));
      }
    } finally {
      setBubbles((list) => list.map((b) => (b.status === "streaming" ? { ...b, status: "interrupted", note: t("assistant.interrupted") } : b)));
      setBusy(false);
      setStatus(null);
      abort.current = null;
    }
  }

  return (
    <div className="chat-main">
      <div className="chat-thread" aria-live="polite">
        {bubbles.length === 0 ? (
          <div className="card stack" style={{ gap: 8 }}>
            <p>{t("assistant.welcome")}</p>
            <p className="muted" style={{ fontSize: 13 }}>{t("assistant.noAccess")}</p>
          </div>
        ) : null}
        {bubbles.map((b) => (
          <div
            key={b.key}
            className={`bubble bubble-${b.role}${b.status === "error" ? " bubble-error" : ""}`}
            data-testid={`bubble-${b.role}`}
          >
            {b.role === "assistant" && b.agent ? (
              <div className="bubble-meta">
                <span aria-hidden>{b.agent.avatar}</span> {b.agent.name}
              </div>
            ) : null}
            {b.content || (b.status === "streaming" ? "…" : "")}
            {b.note ? <div className="bubble-meta" style={{ marginTop: 8, marginBottom: 0 }}>{b.note}</div> : null}
            {b.meta ? <div className="bubble-meta" style={{ marginTop: 8, marginBottom: 0 }}>{b.meta}</div> : null}
          </div>
        ))}
        <div ref={end} />
      </div>
      {error ? <p role="alert" className="alert alert-error" style={{ marginBottom: 8 }}>{error}</p> : null}
      {status ? <p className="muted" role="status" style={{ fontSize: 13, marginBottom: 6 }}>{status}</p> : null}
      <form
        className="chat-composer"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <label htmlFor="chat-input" className="sr-only">{t("assistant.placeholder")}</label>
        <textarea
          id="chat-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void send();
            }
          }}
          placeholder={t("assistant.placeholder")}
          rows={2}
          maxLength={20000}
        />
        {busy ? (
          <button type="button" className="btn btn-ghost" onClick={() => abort.current?.abort()}>{t("assistant.stop")}</button>
        ) : (
          <button type="submit" className="btn btn-primary" disabled={!text.trim()}>{t("assistant.send")}</button>
        )}
      </form>
    </div>
  );
}
