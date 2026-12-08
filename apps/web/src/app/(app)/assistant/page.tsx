import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { ConversationSidebar } from "@/components/conversation-list";

export const metadata = { title: t("nav.assistant") };

export default async function Page() {
  await requireMe("/assistant");
  const api = await serverApi();
  const [conversations, agents] = await Promise.all([api.GET("/api/v1/conversations"), api.GET("/api/v1/agents")]);
  return (
    <>
      <header className="page-head">
        <h1>{t("assistant.title")}</h1>
      </header>
      <div className="chat">
        <ConversationSidebar conversations={conversations.data ?? []} agents={agents.data ?? []} />
        <section className="card stack" style={{ gap: 8, alignSelf: "start" }}>
          <p>{t("assistant.welcome")}</p>
          <p className="muted" style={{ fontSize: 13 }}>{t("assistant.noAccess")}</p>
        </section>
      </div>
    </>
  );
}
