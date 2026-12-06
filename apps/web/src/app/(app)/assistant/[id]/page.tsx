import { notFound } from "next/navigation";
import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { deleteConversationAction, setConversationAgentAction } from "@/app/actions/agents";
import { Chat } from "@/components/chat";
import { ConversationSidebar } from "@/components/conversation-list";

export const metadata = { title: t("nav.assistant") };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  await requireMe(`/assistant/${id}`);
  const api = await serverApi();
  const [conv, conversations, agents] = await Promise.all([
    api.GET("/api/v1/conversations/{conversation_id}", { params: { path: { conversation_id: id } } }),
    api.GET("/api/v1/conversations"),
    api.GET("/api/v1/agents"),
  ]);
  if (!conv.data) notFound();
  const c = conv.data;
  const active = (agents.data ?? []).filter((a) => a.is_active);
  return (
    <div className="chat">
      <ConversationSidebar conversations={conversations.data ?? []} agents={agents.data ?? []} current={c.id} />
      <section className="stack" style={{ gap: 12, minHeight: 0 }}>
        <header style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <h1 style={{ fontSize: 20, flex: 1, minWidth: 200 }}>{c.title}</h1>
          <form action={setConversationAgentAction} style={{ display: "flex", gap: 8 }}>
            <input type="hidden" name="id" value={c.id} />
            <label htmlFor="conv-agent" className="sr-only">{t("assistant.agent")}</label>
            <select id="conv-agent" name="agent_id" defaultValue={c.agent?.id ?? ""} style={{ width: 240 }}>
              <option value="">{t("assistant.auto")}</option>
              {active.map((a) => (
                <option key={a.id} value={a.id}>{`${a.avatar} ${a.name}`}</option>
              ))}
            </select>
            <button type="submit" className="btn btn-ghost">OK</button>
          </form>
          <form action={deleteConversationAction}>
            <input type="hidden" name="id" value={c.id} />
            <button type="submit" className="btn btn-ghost" aria-label={t("assistant.delete")}>{t("assistant.delete")}</button>
          </form>
        </header>
        <Chat key={c.id} conversationId={c.id} initial={c.messages} />
      </section>
    </div>
  );
}
