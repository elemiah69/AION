import { Suspense } from "react";
import { t } from "@aion/i18n";
import { Agenda } from "@/components/agenda";
import { requireMe } from "@/lib/api";

export const metadata = { title: t("nav.calendar") };

export default async function Page() {
  await requireMe("/agenda");
  return (
    <>
      <header className="page-head">
        <h1>{t("nav.calendar")}</h1>
        <p className="muted">{t("calendar.subtitle")}</p>
      </header>
      <section className="card">
        <Suspense fallback={<p className="empty">{t("common.loading")}</p>}>
          <Agenda days={14} empty={t("calendar.empty")} />
        </Suspense>
      </section>
    </>
  );
}
