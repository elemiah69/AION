"use client";

import { useActionState } from "react";
import type { GoogleConnection } from "@aion/api-client";
import { t } from "@aion/i18n";
import { connectGoogleAction, disconnectGoogleAction } from "@/app/actions/connections";
import { initialFormState } from "@/lib/form";
import { FormMessage } from "./forms";

function Access({ label, granted }: { label: string; granted: boolean }) {
  return (
    <li style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
      <span>{label}</span>
      <span className={granted ? "badge badge-ok" : "badge"}>{granted ? t("connections.readOnly") : t("connections.notGranted")}</span>
    </li>
  );
}

export function GoogleConnectionCard({ connection, notice }: { connection: GoogleConnection; notice: { error?: string; success?: string } }) {
  const [connectState, connect, connecting] = useActionState(connectGoogleAction, initialFormState);
  const [disconnectState, disconnect, disconnecting] = useActionState(disconnectGoogleAction, initialFormState);
  const { status, configured } = connection;
  const latest = connectState.error ? connectState : disconnectState.error || disconnectState.success ? disconnectState : notice;
  const partial = status === "active" && !(connection.calendar && connection.gmail);
  return (
    <section className="card stack" aria-labelledby="google-title">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <h2 id="google-title">{t("connections.google")}</h2>
        <span className={status === "active" ? "badge badge-ok" : "badge"}>{t(`connections.status.${status}`)}</span>
      </div>
      <FormMessage state={latest} />
      {status === "disconnected" ? (
        <p className="muted">{t("connections.googleHelp")}</p>
      ) : (
        <>
          {connection.email ? <p>{connection.email}</p> : null}
          <ul className="stack" style={{ gap: 8, listStyle: "none", padding: 0, margin: 0 }}>
            <Access label={t("connections.calendar")} granted={connection.calendar} />
            <Access label={t("connections.gmail")} granted={connection.gmail} />
          </ul>
        </>
      )}
      {status === "expired" ? <p className="muted">{t("connections.expiredHelp")}</p> : null}
      {partial ? <p className="muted">{t("connections.partialHelp")}</p> : null}
      <p className="muted" style={{ fontSize: 13 }}>{t("connections.privacy")}</p>
      {!configured ? <p className="muted">{t("connections.notConfigured")}</p> : null}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {configured && (status !== "active" || partial) ? (
          <form action={connect}>
            <button type="submit" className="btn btn-primary" disabled={connecting}>
              {status === "disconnected" ? t("connections.connect") : t("connections.reconnect")}
            </button>
          </form>
        ) : null}
        {status !== "disconnected" ? (
          <form action={disconnect}>
            <button type="submit" className="btn btn-ghost" disabled={disconnecting}>{t("connections.disconnect")}</button>
          </form>
        ) : null}
      </div>
    </section>
  );
}
