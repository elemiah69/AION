"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { toProblem } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { serverApi } from "@/lib/api";
import type { FormState } from "@/lib/form";

function check(status: number) {
  if (status === 401) redirect("/session/refresh?next=/connexions");
}

export async function connectGoogleAction(): Promise<FormState> {
  const api = await serverApi();
  const r = await api.POST("/api/v1/connections/google/start");
  check(r.response.status);
  if (!r.data) return { error: errorMessage(toProblem(r.error, r.response.status).code) };
  redirect(r.data.authorization_url);
}

export async function disconnectGoogleAction(): Promise<FormState> {
  const api = await serverApi();
  const r = await api.DELETE("/api/v1/connections/google");
  check(r.response.status);
  if (r.response.status !== 204) return { error: errorMessage(toProblem(r.error, r.response.status).code) };
  revalidatePath("/", "layout");
  return { success: t("connections.disconnected") };
}
