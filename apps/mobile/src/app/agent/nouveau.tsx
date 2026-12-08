import { useState } from "react";
import { Text } from "react-native";
import { router } from "expo-router";
import { errorMessage, t } from "@aion/i18n";
import { fontSize } from "@aion/ui-tokens";
import { AgentForm, emptyAgent, type AgentValues } from "@/components/agent-form";
import { Button, Card, Field, LinkText, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

export default function NewAgent() {
  const { api } = useSession();
  const c = useTheme();
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ values: AgentValues; needsLater: string[] } | null>(null);

  async function propose() {
    if (description.trim().length < 10) return setError(t("error.validation_error"));
    setBusy(true);
    setError(null);
    try {
      const { data, error: e } = await api.POST("/api/v1/agents/draft", { body: { description: description.trim() } });
      if (!data) return setError(errorMessage((e as { code?: string })?.code));
      setDraft({
        values: { name: data.name, avatar: data.avatar ?? "🤖", domain: data.domain ?? "", description: data.description ?? "", instructions: data.instructions, autonomy_level: data.autonomy_level ?? 2 },
        needsLater: data.needs_later ?? [],
      });
    } catch {
      setError(errorMessage("network"));
    } finally {
      setBusy(false);
    }
  }

  async function create(v: AgentValues) {
    try {
      const { data, error: e } = await api.POST("/api/v1/agents", { body: { ...v, model_id: null, monthly_budget_usd: null, template_code: null } });
      if (!data) return errorMessage((e as { code?: string })?.code);
      router.replace(`/agent/${data.id}`);
      return null;
    } catch {
      return errorMessage("network");
    }
  }

  return (
    <Screen>
      <Text accessibilityRole="link" onPress={() => router.back()}>
        <LinkText>‹ {t("agents.title")}</LinkText>
      </Text>
      <Title>{t("agents.new")}</Title>
      <Card title={t("agents.builder")}>
        <Field label={t("agents.builder")} value={description} onChangeText={setDescription} placeholder={t("agents.builderHint")} multiline style={{ minHeight: 100, textAlignVertical: "top", paddingTop: 12, color: c.text, borderColor: c.border, borderWidth: 1, borderRadius: 12, paddingHorizontal: 14, fontSize: fontSize.md }} />
        <Message error={error} success={draft ? t("agents.builderReady") : null} />
        {draft?.needsLater.length ? (
          <Muted>
            {t("agents.needsLater")} {draft.needsLater.join(" · ")}
          </Muted>
        ) : null}
        <Button variant="ghost" title={t("agents.builderSubmit")} onPress={() => void propose()} loading={busy} />
      </Card>
      <Card title={draft ? t("agents.create") : t("agents.manual")}>
        <AgentForm key={JSON.stringify(draft?.values ?? null)} initial={draft?.values ?? emptyAgent} submitLabel={t("agents.create")} onSubmit={create} />
      </Card>
    </Screen>
  );
}
