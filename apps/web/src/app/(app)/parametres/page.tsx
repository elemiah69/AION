import { t } from "@aion/i18n";
import { requireMe, serverApi } from "@/lib/api";
import { AiKeys, AiSettingsForm, AiUsageSummary } from "@/components/ai-settings";
import { ProfileForm } from "@/components/profile-form";

export const metadata = { title: t("nav.settings") };

export default async function Page() {
  const me = await requireMe("/parametres");
  const zones = Intl.supportedValuesOf("timeZone");
  if (!zones.includes(me.timezone)) zones.unshift(me.timezone);
  const isAdmin = me.organization.role === "org_admin";
  const api = await serverApi();
  const [models, settings, usage, keys] = await Promise.all([
    api.GET("/api/v1/ai/models"),
    api.GET("/api/v1/ai/settings"),
    api.GET("/api/v1/ai/usage"),
    isAdmin ? api.GET("/api/v1/ai/keys") : Promise.resolve({ data: [] }),
  ]);
  return (
    <>
      <header className="page-head">
        <h1>{t("profile.title")}</h1>
        <p className="muted">{me.email}</p>
      </header>
      <div className="stack">
        <section className="card stack">
          <ProfileForm displayName={me.display_name} timezone={me.timezone} zones={zones} />
        </section>
        <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2>{t("profile.mfa")}</h2>
          <span className={me.mfa_enabled ? "badge badge-ok" : "badge"}>
            {me.mfa_enabled ? t("profile.mfaOn") : t("profile.mfaOff")}
          </span>
        </section>
        {models.data && settings.data && usage.data ? (
          <section className="card stack" aria-labelledby="ai-title">
            <h2 id="ai-title">{t("ai.title")}</h2>
            <AiUsageSummary spent={usage.data.spent_usd} budget={usage.data.budget_usd} />
            {isAdmin ? (
              <>
                <AiSettingsForm settings={settings.data} models={models.data} />
                <h3>{t("ai.keys")}</h3>
                <AiKeys models={models.data} keys={keys.data ?? []} />
              </>
            ) : (
              <p className="muted">{t("ai.adminOnly")}</p>
            )}
          </section>
        ) : null}
      </div>
    </>
  );
}
