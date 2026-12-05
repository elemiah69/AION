import { t } from "@aion/i18n";
import { logoutAction } from "@/app/actions/auth";
import { NavLinks } from "@/components/nav-links";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="shell">
      <aside className="sidebar">
        <span className="brand">{t("app.name")}</span>
        <NavLinks />
        <div className="sidebar-foot">
          <form action={logoutAction}>
            <button type="submit" className="btn btn-ghost btn-block">
              {t("auth.logout")}
            </button>
          </form>
        </div>
      </aside>
      <main className="content">{children}</main>
    </div>
  );
}
