import { Suspense } from "react";
import Link from "next/link";
import { formatDate, t } from "@aion/i18n";
import { Agenda } from "@/components/agenda";
import { requireMe, serverApi } from "@/lib/api";

export const metadata = { title: t("nav.home") };

/*
 * Tableau de bord. Les compteurs reflètent l'état réel du compte : les missions arrivent au sprint 6
 * et valent donc zéro. Aucune donnée d'exemple n'est affichée.
 */
export default async function Home() {
  const me = await requireMe("/");
  const api = await serverApi();
  const [usageRes, agentsRes, googleRes] = await Promise.all([
    api.GET("/api/v1/ai/usage"),
    api.GET("/api/v1/agents"),
    api.GET("/api/v1/connections/google"),
  ]);
  const connected = googleRes.data?.status === "active";
  const usage = usageRes.data;
  const activeAgents = (agentsRes.data ?? []).filter((a) => a.is_active).length;
  const money = (n: number) => `${n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} $`;
  const firstName = me.display_name.split(" ")[0] ?? me.display_name;
  const kpis: { label: Parameters<typeof t>[0]; value: string }[] = [
    { label: "home.activeAgents", value: String(activeAgents) },
    { label: "home.runningMissions", value: "0" },
    { label: "home.doneToday", value: "0" },
    { label: "home.pendingApprovals", value: "0" },
    ...(usage ? [{ label: "home.aiCredits" as const, value: `${money(usage.spent_usd)} / ${money(usage.budget_usd)}` }] : []),
  ];
  return (
    <>
      <header className="page-head">
        <p className="muted">{formatDate(new Date(), me.timezone)}</p>
        <h1>{t("home.greeting", { name: firstName })}</h1>
      </header>
      <div className="grid grid-kpi" style={{ marginBottom: 16 }}>
        {kpis.map((k) => (
          <section key={k.label} className="card" aria-label={t(k.label)}>
            <h3 className="muted">{t(k.label)}</h3>
            <p className="kpi-value">{k.value}</p>
          </section>
        ))}
      </div>
      <div className="grid grid-2">
        <section className="card stack">
          <h2>{t("home.briefing")}</h2>
          <p className="empty">{connected ? t("home.briefingAsk") : t("home.briefingEmpty")}</p>
          <div>
            <Link href={connected ? "/assistant" : "/connexions"} className="btn btn-primary">
              {connected ? t("home.askCta") : t("home.connectCta")}
            </Link>
          </div>
        </section>
        <div className="stack">
          <section className="card">
            <h2>{t("home.agenda")}</h2>
            {connected && googleRes.data?.calendar ? (
              <Suspense fallback={<p className="empty">{t("common.loading")}</p>}>
                <Agenda days={1} empty={t("home.agendaFree")} />
              </Suspense>
            ) : (
              <p className="empty">{t("home.agendaEmpty")}</p>
            )}
          </section>
          <section className="card">
            <h2>{t("home.activity")}</h2>
            <p className="empty">{t("home.activityEmpty")}</p>
          </section>
        </div>
      </div>
    </>
  );
}
