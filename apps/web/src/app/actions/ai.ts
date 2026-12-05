"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { toProblem } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { serverApi } from "@/lib/api";
import type { FormState } from "@/lib/form";

type Provider = "anthropic" | "openai" | "mistral";
const PROVIDERS: Provider[] = ["anthropic", "openai", "mistral"];

function check(status: number) {
  if (status === 401) redirect("/session/refresh?next=/parametres");
}

export async function updateAiSettingsAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await serverApi();
  const budget = Number(String(data.get("monthly_budget_usd") ?? "").replace(",", "."));
  const r = await api.PATCH("/api/v1/ai/settings", {
    body: {
      monthly_budget_usd: Number.isFinite(budget) ? budget : undefined,
      default_model: String(data.get("default_model") ?? "") || undefined,
      fallback_enabled: data.get("fallback_enabled") === "on",
    },
  });
  check(r.response.status);
  if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code) };
  revalidatePath("/parametres");
  return { success: t("ai.settingsSaved") };
}

export async function saveAiKeyAction(_: FormState, data: FormData): Promise<FormState> {
  const provider = String(data.get("provider")) as Provider;
  if (!PROVIDERS.includes(provider)) return { error: errorMessage("validation_error") };
  const intent = String(data.get("intent") ?? "save");
  const api = await serverApi();
  if (intent === "delete") {
    const r = await api.DELETE("/api/v1/ai/keys/{provider}", { params: { path: { provider } } });
    check(r.response.status);
    if (r.response.status !== 204) return { error: errorMessage(toProblem(r.error, r.response.status).code) };
    revalidatePath("/parametres");
    return { success: t("ai.keyDeleted") };
  }
  const r = await api.PUT("/api/v1/ai/keys/{provider}", {
    params: { path: { provider } },
    body: { api_key: String(data.get("api_key") ?? "").trim() },
  });
  check(r.response.status);
  if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code) };
  revalidatePath("/parametres");
  return { success: t("ai.keySaved") };
}
