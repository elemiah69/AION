import Link from "next/link";
import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { toggleAgentAction, newConversationAction } from "@/app/actions/agents";

export const metadata = { title: t("nav.agents") };

const usd = (n: number) => `${n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 4 })} $`;

export default async function Page() {
  await requireMe("/agents");
  const api = await serverApi();
  const [agents, models] = await Promise.all([api.GET("/api/v1/agents"), api.GET("/api/v1/ai/models")]);
  const label = (id: string | null | undefined) =>
    id ? (models.data?.find((m) => m.id === id)?.label ?? id) : t("agents.modelDefault");
  const list = agents.data ?? [];
  return (
    <>
      <header className="page-head" style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "end", flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1>{t("agents.title")}</h1>
          <p className="muted">{t("agents.subtitle")}</p>
        </div>
        <Link href="/agents/nouveau" className="btn btn-primary">
          {t("agents.new")}
        </Link>
      </header>
      {agents.error ? <p role="alert" className="alert alert-error">{t("error.generic")}</p> : null}
      {!agents.error && list.length === 0 ? <p className="empty">{t("agents.empty")}</p> : null}
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fill,minmax(280px,1fr))" }}>
        {list.map((a) => (
          <article key={a.id} className="card stack" style={{ gap: 10, opacity: a.is_active ? 1 : 0.65 }} aria-label={a.name}>
            <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
              <span aria-hidden style={{ fontSize: 28 }}>{a.avatar}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <h2 style={{ fontSize: 16 }}>{a.name}</h2>
                <p className="muted" style={{ fontSize: 13 }}>{a.domain}</p>
              </div>
              <span className={a.is_active ? "badge badge-ok" : "badge"}>{a.is_active ? t("agents.active") : t("agents.inactive")}</span>
            </div>
            <p style={{ fontSize: 14 }}>{a.description}</p>
            <p className="muted" style={{ fontSize: 12 }}>
              {label(a.model_id)} · {t("agents.spent", { spent: usd(a.month_spent_usd) })}
              {a.template_code ? ` · ${t("agents.preconfigured")}` : ""}
            </p>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: "auto" }}>
              {a.is_active ? (
                <form action={newConversationAction}>
                  <input type="hidden" name="agent_id" value={a.id} />
                  <button type="submit" className="btn btn-primary">{t("agents.chat")}</button>
                </form>
              ) : null}
              <Link href={`/agents/${a.id}`} className="btn btn-ghost">{t("agents.edit")}</Link>
              <form action={toggleAgentAction}>
                <input type="hidden" name="id" value={a.id} />
                <input type="hidden" name="active" value={a.is_active ? "0" : "1"} />
                <button type="submit" className="btn btn-ghost">{a.is_active ? t("agents.deactivate") : t("agents.activate")}</button>
              </form>
            </div>
          </article>
        ))}
      </div>
    </>
  );
}
