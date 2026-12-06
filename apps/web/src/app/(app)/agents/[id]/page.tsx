import { notFound } from "next/navigation";
import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { deleteAgentAction } from "@/app/actions/agents";
import { AgentForm } from "@/components/agent-form";

export const metadata = { title: t("agents.edit") };

export default async function Page({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ cree?: string }> }) {
  const { id } = await params;
  const { cree } = await searchParams;
  await requireMe(`/agents/${id}`);
  const api = await serverApi();
  const [agent, models] = await Promise.all([
    api.GET("/api/v1/agents/{agent_id}", { params: { path: { agent_id: id } } }),
    api.GET("/api/v1/ai/models"),
  ]);
  if (!agent.data) notFound();
  const a = agent.data;
  return (
    <>
      <header className="page-head">
        <h1>
          <span aria-hidden>{a.avatar}</span> {a.name}
        </h1>
        <p className="muted">{a.domain}</p>
      </header>
      {cree ? <p role="status" className="alert alert-success" style={{ marginBottom: 16 }}>{t("agents.saved")}</p> : null}
      <section className="card stack" style={{ maxWidth: 720 }}>
        <AgentForm
          models={models.data ?? []}
          initial={{
            id: a.id,
            name: a.name,
            avatar: a.avatar,
            domain: a.domain,
            description: a.description,
            instructions: a.instructions,
            model_id: a.model_id ?? "",
            autonomy_level: String(a.autonomy_level),
            monthly_budget_usd: a.monthly_budget_usd == null ? "" : String(a.monthly_budget_usd),
            instructions_version: a.instructions_version,
          }}
        />
        <form action={deleteAgentAction} style={{ borderTop: "1px solid var(--aion-border)", paddingTop: 16 }}>
          <input type="hidden" name="id" value={a.id} />
          <p className="muted" style={{ marginBottom: 8, fontSize: 13 }}>{t("agents.deleteConfirm")}</p>
          <button type="submit" className="btn btn-ghost" style={{ color: "var(--aion-danger)" }}>{t("agents.delete")}</button>
        </form>
      </section>
    </>
  );
}
