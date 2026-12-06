"use client";

import { useActionState } from "react";
import type { components } from "@aion/api-client";
import { t } from "@aion/i18n";
import { saveAiKeyAction, updateAiSettingsAction } from "@/app/actions/ai";
import { initialFormState } from "@/lib/form";
import { FormMessage } from "./forms";

type Model = components["schemas"]["ModelOut"];
type Settings = components["schemas"]["SettingsOut"];
type Key = components["schemas"]["KeyOut"];

const usd = (n: number) => `${n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} $`;

export function AiSettingsForm({ settings, models }: { settings: Settings; models: Model[] }) {
  const [state, action, pending] = useActionState(updateAiSettingsAction, initialFormState);
  return (
    <form action={action} className="stack" style={{ maxWidth: 420 }}>
      <FormMessage state={state} />
      <div className="field">
        <label htmlFor="f-budget">{t("ai.budget")}</label>
        <input id="f-budget" name="monthly_budget_usd" type="number" min={0} step="0.5" defaultValue={settings.monthly_budget_usd} />
      </div>
      <div className="field">
        <label htmlFor="f-model">{t("ai.defaultModel")}</label>
        <select id="f-model" name="default_model" defaultValue={settings.default_model}>
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {`${m.provider_label} · ${m.label}${m.available ? "" : ` (${t("ai.noKey").toLowerCase()})`}`}
            </option>
          ))}
        </select>
      </div>
      <label style={{ display: "flex", gap: 8, alignItems: "center", minHeight: 44 }}>
        <input type="checkbox" name="fallback_enabled" defaultChecked={settings.fallback_enabled} style={{ width: 20, minHeight: 20 }} />
        {t("ai.fallback")}
      </label>
      <button type="submit" className="btn btn-primary" disabled={pending}>
        {t("ai.saveSettings")}
      </button>
    </form>
  );
}

function KeyRow({ provider, label, own, platform }: { provider: string; label: string; own?: Key; platform: boolean }) {
  const [state, action, pending] = useActionState(saveAiKeyAction, initialFormState);
  const status = own ? t("ai.ownKey", { last4: own.last4 }) : platform ? t("ai.platformKey") : t("ai.noKey");
  return (
    <form action={action} className="stack" style={{ borderTop: "1px solid var(--aion-border)", paddingTop: 12 }}>
      <input type="hidden" name="provider" value={provider} />
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <h3>{label}</h3>
        <span className={own || platform ? "badge badge-ok" : "badge"}>{status}</span>
      </div>
      <FormMessage state={state} />
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <input
          name="api_key"
          type="password"
          autoComplete="off"
          aria-label={`${label} : ${t("ai.keyPlaceholder")}`}
          placeholder={t("ai.keyPlaceholder")}
          minLength={20}
          style={{ flex: "1 1 220px" }}
        />
        <button type="submit" name="intent" value="save" className="btn btn-primary" disabled={pending}>
          {t("ai.saveKey")}
        </button>
        {own ? (
          <button type="submit" name="intent" value="delete" className="btn btn-ghost" disabled={pending} formNoValidate>
            {t("ai.deleteKey")}
          </button>
        ) : null}
      </div>
    </form>
  );
}

export function AiKeys({ models, keys }: { models: Model[]; keys: Key[] }) {
  const providers = [...new Map(models.map((m) => [m.provider, m])).values()];
  return (
    <div className="stack">
      <p className="muted">{t("ai.keysHelp")}</p>
      {providers.map((m) => {
        const own = keys.find((k) => k.provider === m.provider);
        return <KeyRow key={m.provider} provider={m.provider} label={m.provider_label} own={own} platform={!own && m.available} />;
      })}
    </div>
  );
}

export function AiUsageSummary({ spent, budget }: { spent: number; budget: number }) {
  const pct = budget > 0 ? Math.min(100, (spent / budget) * 100) : 100;
  return (
    <div className="stack" style={{ gap: 8 }}>
      <p>{t("ai.spent", { spent: usd(spent), budget: usd(budget) })}</p>
      <div role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)} style={{ height: 8, borderRadius: 999, background: "var(--aion-surface-muted)" }}>
        <div style={{ width: `${pct}%`, height: "100%", borderRadius: 999, background: pct >= 100 ? "var(--aion-danger)" : "var(--aion-accent)" }} />
      </div>
    </div>
  );
}
