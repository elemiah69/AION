import { t } from "@aion/i18n";

export function AuthShell({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="auth">
      <section className="auth-hero" aria-hidden="true">
        <span className="brand">{t("app.name")}</span>
        <div>
          <h1>{t("app.tagline")}</h1>
          <p>{t("app.subtitle")}</p>
        </div>
        <span />
      </section>
      <main className="auth-main">
        <div className="auth-card stack">
          <h1>{title}</h1>
          {children}
        </div>
      </main>
    </div>
  );
}
