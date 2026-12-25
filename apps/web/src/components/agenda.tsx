import Link from "next/link";
import { toProblem } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { serverApi } from "@/lib/api";
import { EventList } from "./event-list";

/** Rendez-vous lus dans Google Agenda au moment de l'affichage ; rien n'est conservé. */
export async function Agenda({ days, empty }: { days: number; empty: string }) {
  const api = await serverApi();
  const r = await api.GET("/api/v1/calendar/events", { params: { query: { days } } });
  if (!r.data) {
    const { code } = toProblem(r.error, r.response.status);
    const toConnect = code === "google_not_connected" || code === "google_reconnect";
    return (
      <div className="stack">
        <p className="empty">{code === "google_not_connected" ? t("home.agendaEmpty") : errorMessage(code)}</p>
        {toConnect ? (
          <div>
            <Link href="/connexions" className="btn btn-primary">{t("home.connectCta")}</Link>
          </div>
        ) : null}
      </div>
    );
  }
  return (
    <div className="stack">
      {r.data.events.length ? <EventList events={r.data.events} timeZone={r.data.timezone} /> : <p className="empty">{empty}</p>}
      {r.data.truncated ? <p className="muted">{t("calendar.truncated")}</p> : null}
      <p className="muted" style={{ fontSize: 13 }}>
        {t("calendar.timezone", { zone: r.data.timezone })} <Link href="/parametres">{t("calendar.changeTimezone")}</Link>
      </p>
    </div>
  );
}
