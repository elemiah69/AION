"use client";

import { useActionState } from "react";
import type { AiModel } from "@aion/api-client";
import { t, type MessageKey } from "@aion/i18n";
import { draftAgentAction, saveAgentAction, type DraftState } from "@/app/actions/agents";
import { initialFormState } from "@/lib/form";
import { FormMessage } from "./forms";

export interface AgentValues {
  id?: string;
  name: string;
  avatar: string;
  domain: string;
  description: string;
  instructions: string;
  model_id: string;
  autonomy_level: string;
  monthly_budget_usd: string;
  instructions_version?: number;
}

export const emptyAgent: AgentValues = {
  name: "",
  avatar: "🤖",
  domain: "",
  description: "",
  instructions: "",
  model_id: "",
  autonomy_level: "2",
  monthly_budget_usd: "",
};

export function AgentForm({ initial, models }: { initial: AgentValues; models: AiModel[] }) {
  const [state, action, pending] = useActionState(saveAgentAction, initialFormState);
  const v = { ...initial, ...(state.values ?? {}) };
  // La clé force le rendu des valeurs par défaut quand une proposition arrive
  return (
    <form action={action} className="stack" key={JSON.stringify(initial)} aria-label={t("agents.title")}>
      {v.id ? <input type="hidden" name="id" value={v.id} /> : null}
      <FormMessage state={state} />
      <div style={{ display: "grid", gridTemplateColumns: "120px 1fr", gap: 12 }}>
        <div className="field">
          <label htmlFor="f-avatar">{t("agents.avatar")}</label>
          <input id="f-avatar" name="avatar" defaultValue={v.avatar} maxLength={16} required />
        </div>
        <div className="field">
          <label htmlFor="f-name">{t("agents.name")}</label>
          <input id="f-name" name="name" defaultValue={v.name} maxLength={80} required />
        </div>
      </div>
      <div className="field">
        <label htmlFor="f-domain">{t("agents.domain")}</label>
        <input id="f-domain" name="domain" defaultValue={v.domain} maxLength={120} />
      </div>
      <div className="field">
        <label htmlFor="f-description">{t("agents.description")}</label>
        <input id="f-description" name="description" defaultValue={v.description} maxLength={400} />
      </div>
      <div className="field">
        <label htmlFor="f-instructions">{t("agents.instructions")}</label>
        <textarea id="f-instructions" name="instructions" defaultValue={v.instructions} rows={8} required maxLength={20000} />
        {v.instructions_version ? <small>{t("agents.instructionsHint", { version: v.instructions_version })}</small> : null}
      </div>
      <div className="field">
        <label htmlFor="f-model">{t("agents.model")}</label>
        <select id="f-model" name="model_id" defaultValue={v.model_id}>
          <option value="">{t("agents.modelDefault")}</option>
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {`${m.provider_label} · ${m.label}${m.available ? "" : ` (${t("ai.noKey").toLowerCase()})`}`}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="f-autonomy">{t("agents.autonomy")}</label>
        <select id="f-autonomy" name="autonomy_level" defaultValue={v.autonomy_level}>
          {[1, 2, 3, 4].map((n) => (
            <option key={n} value={n}>
              {t(`agents.autonomy.${n}` as MessageKey)}
            </option>
          ))}
        </select>
        <small>{t("agents.autonomyHint")}</small>
      </div>
      <div className="field">
        <label htmlFor="f-budget">{t("agents.budget")}</label>
        <input id="f-budget" name="monthly_budget_usd" type="number" min={0} step="0.5" defaultValue={v.monthly_budget_usd} />
        <small>{t("agents.budgetHint")}</small>
      </div>
      <button type="submit" className="btn btn-primary" disabled={pending}>
        {v.id ? t("agents.save") : t("agents.create")}
      </button>
    </form>
  );
}

export function AgentBuilder({ models }: { models: AiModel[] }) {
  const [state, action, pending] = useActionState<DraftState, FormData>(draftAgentAction, {});
  const current = state.values ? state : null;
  return (
    <div className="stack">
      <section className="card stack">
        <h2>{t("agents.builder")}</h2>
        <form action={action} className="stack">
          <div className="field">
            <label htmlFor="f-nl" className="sr-only">
              {t("agents.builder")}
            </label>
            <textarea id="f-nl" name="description_nl" rows={4} minLength={10} maxLength={4000} required defaultValue={state.description} placeholder={t("agents.builderHint")} />
          </div>
          {state.error ? <p role="alert" className="alert alert-error">{state.error}</p> : null}
          {state.success ? <p role="status" className="alert alert-success">{state.success}</p> : null}
          {current?.needsLater?.length ? (
            <div className="alert" style={{ background: "var(--aion-surface-muted)" }}>
              <p>{t("agents.needsLater")}</p>
              <ul style={{ margin: "6px 0 0 18px" }}>
                {current.needsLater.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <button type="submit" className="btn btn-ghost" disabled={pending} aria-busy={pending}>
            {pending ? t("common.loading") : t("agents.builderSubmit")}
          </button>
        </form>
      </section>
      <section className="card stack">
        <h2>{current?.values ? t("agents.create") : t("agents.manual")}</h2>
        <AgentForm initial={{ ...emptyAgent, ...(current?.values ?? {}) }} models={models} />
      </section>
    </div>
  );
}
