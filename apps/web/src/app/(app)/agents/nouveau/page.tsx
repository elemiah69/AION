import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { AgentBuilder } from "@/components/agent-form";

export const metadata = { title: t("agents.new") };

export default async function Page() {
  await requireMe("/agents/nouveau");
  const models = (await (await serverApi()).GET("/api/v1/ai/models")).data ?? [];
  return (
    <>
      <header className="page-head">
        <h1>{t("agents.new")}</h1>
      </header>
      <AgentBuilder models={models} />
    </>
  );
}
