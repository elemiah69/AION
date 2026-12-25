import { errorMessage, t } from "@aion/i18n";
import { GoogleConnectionCard } from "@/components/google-connection";
import { requireMe, serverApi } from "@/lib/api";

export const metadata = { title: t("nav.connections") };

export default async function Page({ searchParams }: { searchParams: Promise<{ erreur?: string; connecte?: string }> }) {
  await requireMe("/connexions");
  const { erreur, connecte } = await searchParams;
  const { data } = await (await serverApi()).GET("/api/v1/connections/google");
  const notice = erreur
    ? { error: errorMessage(String(erreur)) }
    : connecte && data?.status === "active"
      ? { success: t("connections.connected") }
      : {};
  return (
    <>
      <header className="page-head">
        <h1>{t("nav.connections")}</h1>
        <p className="muted">{t("connections.subtitle")}</p>
      </header>
      {data ? <GoogleConnectionCard connection={data} notice={notice} /> : <p className="alert alert-error">{t("error.generic")}</p>}
    </>
  );
}
