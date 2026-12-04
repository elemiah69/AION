import { t } from "@aion/i18n";
import { NAV } from "@/lib/nav";

export function ComingSoon({ href }: { href: string }) {
  const item = NAV.find((n) => n.href === href)!;
  return (
    <>
      <header className="page-head">
        <h1>{t(item.label)}</h1>
      </header>
      <section className="card">
        <h2>{t("soon.title")}</h2>
        <p className="empty">{t("soon.body", { sprint: item.sprint ?? "?" })}</p>
      </section>
    </>
  );
}
