import type { CalendarEvent } from "@aion/api-client";
import { formatDate, t } from "@aion/i18n";

const dayKey = (iso: string, timeZone: string) => new Intl.DateTimeFormat("fr-CA", { timeZone }).format(new Date(iso));

/** Rendez-vous groupés par jour, dans le fuseau du profil. */
export function EventList({ events, timeZone }: { events: CalendarEvent[]; timeZone: string }) {
  const time = new Intl.DateTimeFormat("fr", { hour: "2-digit", minute: "2-digit", timeZone });
  const days = new Map<string, CalendarEvent[]>();
  for (const e of events) {
    const key = dayKey(e.start, timeZone);
    days.set(key, [...(days.get(key) ?? []), e]);
  }
  const hours = (e: CalendarEvent) => {
    if (!e.all_day) return `${time.format(new Date(e.start))} – ${time.format(new Date(e.end))}`;
    // Google donne une fin exclue : le dernier jour est la veille
    const last = new Date(new Date(e.end).getTime() - 1);
    return dayKey(last.toISOString(), timeZone) === dayKey(e.start, timeZone)
      ? t("calendar.allDay")
      : t("calendar.until", { date: formatDate(last, timeZone) });
  };
  return (
    <div className="stack">
      {[...days].map(([key, list]) => (
        <section key={key} className="stack" style={{ gap: 8 }}>
          <h3>{formatDate(new Date(list[0]!.start), timeZone)}</h3>
          <ul className="stack" style={{ gap: 8, listStyle: "none", padding: 0, margin: 0 }}>
            {list.map((e, i) => (
              <li key={`${e.start}-${i}`} style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
                <span className="muted" style={{ minWidth: 120 }}>{hours(e)}</span>
                <span style={{ flex: "1 1 200px" }}>
                  <strong>{e.title}</strong>
                  <span className="muted" style={{ display: "block", fontSize: 13 }}>{[e.location, e.calendar].filter(Boolean).join(" · ")}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
