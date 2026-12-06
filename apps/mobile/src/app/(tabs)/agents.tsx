import { useCallback, useState } from "react";
import { Pressable, Switch, Text, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import type { Agent } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { fontSize, spacing } from "@aion/ui-tokens";
import { Button, Card, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

export default function AgentsScreen() {
  const { api } = useSession();
  const c = useTheme();
  const [agents, setAgents] = useState<Agent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const { data, error: e } = await api.GET("/api/v1/agents");
      setError(data ? null : errorMessage((e as { code?: string })?.code));
      if (data) setAgents(data);
    } catch {
      setError(errorMessage("network"));
    }
  }, [api]);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  async function toggle(a: Agent) {
    setAgents((list) => list?.map((x) => (x.id === a.id ? { ...x, is_active: !a.is_active } : x)) ?? null);
    const { data } = await api.PATCH("/api/v1/agents/{agent_id}", {
      params: { path: { agent_id: a.id } },
      body: { is_active: !a.is_active, clear_budget: false },
    });
    if (!data) void load();
  }

  async function chat(a: Agent) {
    const { data, error: e } = await api.POST("/api/v1/conversations", { body: { agent_id: a.id } });
    if (data) router.push(`/conversation/${data.id}`);
    else setError(errorMessage((e as { code?: string })?.code));
  }

  return (
    <Screen>
      <Title>{t("agents.title")}</Title>
      <Muted>{t("agents.subtitle")}</Muted>
      <Button title={t("agents.new")} onPress={() => router.push("/agent/nouveau")} />
      <Message error={error} />
      {agents === null && !error ? <Muted>{t("common.loading")}</Muted> : null}
      {agents?.length === 0 ? <Muted>{t("agents.empty")}</Muted> : null}
      {agents?.map((a) => (
        <Card key={a.id} style={{ opacity: a.is_active ? 1 : 0.6 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
            <Text style={{ fontSize: 28 }} accessibilityElementsHidden>
              {a.avatar}
            </Text>
            <Pressable style={{ flex: 1 }} onPress={() => router.push(`/agent/${a.id}`)} accessibilityRole="button" accessibilityLabel={`${t("agents.edit")} ${a.name}`}>
              <Text style={{ color: c.text, fontSize: fontSize.md, fontWeight: "700" }}>{a.name}</Text>
              <Text style={{ color: c.textMuted, fontSize: fontSize.sm }}>{a.domain}</Text>
            </Pressable>
            <Switch
              value={a.is_active}
              onValueChange={() => void toggle(a)}
              accessibilityLabel={a.is_active ? t("agents.deactivate") : t("agents.activate")}
              trackColor={{ true: c.accent, false: c.border }}
            />
          </View>
          <Muted>{a.description}</Muted>
          {a.is_active ? <Button variant="ghost" title={t("agents.chat")} onPress={() => void chat(a)} /> : null}
        </Card>
      ))}
    </Screen>
  );
}
