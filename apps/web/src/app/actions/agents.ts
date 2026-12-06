"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { toProblem } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { serverApi } from "@/lib/api";
import type { FormState } from "@/lib/form";

function check(status: number, next: string) {
  if (status === 401) redirect(`/session/refresh?next=${encodeURIComponent(next)}`);
}

const str = (data: FormData, key: string) => String(data.get(key) ?? "").trim();

function agentBody(data: FormData) {
  const budget = str(data, "monthly_budget_usd").replace(",", ".");
  return {
    name: str(data, "name"),
    avatar: str(data, "avatar") || "🤖",
    domain: str(data, "domain"),
    description: str(data, "description"),
    instructions: str(data, "instructions"),
    model_id: str(data, "model_id") || null,
    autonomy_level: Number(str(data, "autonomy_level") || 2) as 1 | 2 | 3 | 4,
    budget: budget === "" ? null : Number(budget),
  };
}

const FIELDS = ["name", "avatar", "domain", "description", "instructions", "model_id", "autonomy_level", "monthly_budget_usd"];
const keep = (data: FormData) => Object.fromEntries(FIELDS.map((k) => [k, str(data, k)]));

export async function saveAgentAction(_: FormState, data: FormData): Promise<FormState> {
  const id = str(data, "id");
  const b = agentBody(data);
  if (b.budget !== null && !Number.isFinite(b.budget)) return { error: errorMessage("validation_error"), values: keep(data) };
  const api = await serverApi();
  if (!id) {
    const r = await api.POST("/api/v1/agents", {
      body: { ...b, monthly_budget_usd: b.budget, template_code: str(data, "template_code") || null },
    });
    check(r.response.status, "/agents/nouveau");
    if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code), values: keep(data) };
    revalidatePath("/agents");
    redirect(`/agents/${r.data.id}?cree=1`);
  }
  const r = await api.PATCH("/api/v1/agents/{agent_id}", {
    params: { path: { agent_id: id } },
    body: {
      ...b,
      model_id: b.model_id ?? "",
      monthly_budget_usd: b.budget ?? undefined,
      clear_budget: b.budget === null,
    },
  });
  check(r.response.status, `/agents/${id}`);
  if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code), values: keep(data) };
  revalidatePath("/agents");
  revalidatePath(`/agents/${id}`);
  return { success: t("agents.saved") };
}

export async function toggleAgentAction(data: FormData) {
  const id = str(data, "id");
  const api = await serverApi();
  const r = await api.PATCH("/api/v1/agents/{agent_id}", {
    params: { path: { agent_id: id } },
    body: { is_active: str(data, "active") === "1", clear_budget: false },
  });
  check(r.response.status, "/agents");
  revalidatePath("/agents");
}

export async function deleteAgentAction(data: FormData) {
  const id = str(data, "id");
  const api = await serverApi();
  const r = await api.DELETE("/api/v1/agents/{agent_id}", { params: { path: { agent_id: id } } });
  check(r.response.status, `/agents/${id}`);
  revalidatePath("/agents");
  redirect("/agents");
}

export interface DraftState extends FormState {
  needsLater?: string[];
  description?: string;
}

export async function draftAgentAction(_: DraftState, data: FormData): Promise<DraftState> {
  const description = str(data, "description_nl");
  const api = await serverApi();
  const r = await api.POST("/api/v1/agents/draft", { body: { description } });
  check(r.response.status, "/agents/nouveau");
  if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code), description };
  const d = r.data;
  return {
    success: t("agents.builderReady"),
    description,
    needsLater: d.needs_later ?? [],
    values: {
      name: d.name,
      avatar: d.avatar ?? "🤖",
      domain: d.domain ?? "",
      description: d.description ?? "",
      instructions: d.instructions,
      autonomy_level: String(d.autonomy_level ?? 2),
    },
  };
}

// --- Conversations ------------------------------------------------------------------------

export async function newConversationAction(data: FormData) {
  const agentId = str(data, "agent_id");
  const api = await serverApi();
  const r = await api.POST("/api/v1/conversations", { body: { agent_id: agentId || null } });
  check(r.response.status, "/assistant");
  if (!r.data) redirect("/assistant?erreur=1");
  redirect(`/assistant/${r.data.id}`);
}

export async function setConversationAgentAction(data: FormData) {
  const id = str(data, "id");
  const agentId = str(data, "agent_id");
  const api = await serverApi();
  const r = await api.PATCH("/api/v1/conversations/{conversation_id}", {
    params: { path: { conversation_id: id } },
    body: agentId ? { agent_id: agentId, auto_agent: false } : { auto_agent: true },
  });
  check(r.response.status, `/assistant/${id}`);
  revalidatePath(`/assistant/${id}`);
}

export async function deleteConversationAction(data: FormData) {
  const id = str(data, "id");
  const api = await serverApi();
  const r = await api.DELETE("/api/v1/conversations/{conversation_id}", {
    params: { path: { conversation_id: id } },
  });
  check(r.response.status, "/assistant");
  revalidatePath("/assistant");
  redirect("/assistant");
}
