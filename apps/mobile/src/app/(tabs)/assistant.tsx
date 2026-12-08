import { useCallback, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import type { Agent, Conversation } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { fontSize, radius, spacing } from "@aion/ui-tokens";
import { Button, Card, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

export default function AssistantScreen() {
  const { api } = useSession();
  const c = useTheme();
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentId, setAgentId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useFocusEffect(
    useCallback(() => {
      (async () => {
        try {
          const [conv, ag] = await Promise.all([api.GET("/api/v1/conversations"), api.GET("/api/v1/agents")]);
          if (conv.data) setConversations(conv.data);
          if (ag.data) setAgents(ag.data.filter((a) => a.is_active));
          setError(conv.data ? null : errorMessage((conv.error as { code?: string })?.code));
        } catch {
          setError(errorMessage("network"));
        }
      })();
    }, [api]),
  );

  async function start() {
    setBusy(true);
    try {
      const { data, error: e } = await api.POST("/api/v1/conversations", { body: { agent_id: agentId } });
      if (data) router.push(`/conversation/${data.id}`);
      else setError(errorMessage((e as { code?: string })?.code));
    } catch {
      setError(errorMessage("network"));
    } finally {
      setBusy(false);
    }
  }

  const chip = (selected: boolean) => ({
    minHeight: 40,
    justifyContent: "center" as const,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: selected ? c.accent : c.border,
    backgroundColor: selected ? c.accentSoft : c.surface,
  });

  return (
    <Screen>
      <Title>{t("assistant.title")}</Title>
      <Muted>{t("assistant.noAccess")}</Muted>
      <Card title={t("assistant.new")}>
        <Text style={{ color: c.textMuted, fontSize: fontSize.sm }}>{t("assistant.agent")}</Text>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
          <Pressable accessibilityRole="radio" accessibilityState={{ checked: agentId === null }} onPress={() => setAgentId(null)} style={chip(agentId === null)}>
            <Text style={{ color: c.text }}>{t("assistant.auto")}</Text>
          </Pressable>
          {agents.map((a) => (
            <Pressable key={a.id} accessibilityRole="radio" accessibilityState={{ checked: agentId === a.id }} onPress={() => setAgentId(a.id)} style={chip(agentId === a.id)}>
              <Text style={{ color: c.text }}>{`${a.avatar} ${a.name}`}</Text>
            </Pressable>
          ))}
        </View>
        <Button title={t("assistant.new")} onPress={() => void start()} loading={busy} />
      </Card>
      <Message error={error} />
      <Text accessibilityRole="header" style={{ color: c.text, fontSize: fontSize.lg, fontWeight: "600" }}>
        {t("assistant.history")}
      </Text>
      {conversations === null && !error ? <Muted>{t("common.loading")}</Muted> : null}
      {conversations?.length === 0 ? <Muted>{t("assistant.empty")}</Muted> : null}
      {conversations?.map((conv) => (
        <Pressable key={conv.id} accessibilityRole="button" onPress={() => router.push(`/conversation/${conv.id}`)}>
          <Card>
            <Text style={{ color: c.text, fontSize: fontSize.md, fontWeight: "600" }} numberOfLines={1}>
              {conv.title}
            </Text>
            <Muted>{conv.agent ? `${conv.agent.avatar} ${conv.agent.name}` : t("assistant.auto")}</Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
