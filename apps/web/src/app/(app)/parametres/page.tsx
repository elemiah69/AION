import { t } from "@aion/i18n";
import { requireMe } from "@/lib/api";
import { ProfileForm } from "@/components/profile-form";

export const metadata = { title: t("nav.settings") };

export default async function Page() {
  const me = await requireMe("/parametres");
  const zones = Intl.supportedValuesOf("timeZone");
  if (!zones.includes(me.timezone)) zones.unshift(me.timezone);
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
      </div>
    </>
  );
}
