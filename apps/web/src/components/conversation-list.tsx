import Link from "next/link";
import type { Agent, Conversation } from "@aion/api-client";
import { t } from "@aion/i18n";
import { newConversationAction } from "@/app/actions/agents";

export function ConversationSidebar({ conversations, agents, current }: { conversations: Conversation[]; agents: Agent[]; current?: string }) {
  return (
    <aside className="card stack" style={{ padding: 12, gap: 12 }}>
      <form action={newConversationAction} className="stack" style={{ gap: 8 }}>
        <label htmlFor="new-agent" className="sr-only">{t("assistant.agent")}</label>
        <select id="new-agent" name="agent_id" defaultValue="">
          <option value="">{t("assistant.auto")}</option>
          {agents.filter((a) => a.is_active).map((a) => (
            <option key={a.id} value={a.id}>{`${a.avatar} ${a.name}`}</option>
          ))}
        </select>
        <button type="submit" className="btn btn-primary">{t("assistant.new")}</button>
      </form>
      <nav className="chat-list" aria-label={t("assistant.history")}>
        {conversations.length === 0 ? <p className="empty">{t("assistant.empty")}</p> : null}
        {conversations.map((c) => (
          <Link key={c.id} href={`/assistant/${c.id}`} aria-current={c.id === current ? "page" : undefined}>
            {c.agent ? `${c.agent.avatar} ` : ""}
            {c.title}
          </Link>
        ))}
      </nav>
    </aside>
  );
}
