import { useEffect, useState } from "react";
import { Text } from "react-native";
import { router, useLocalSearchParams } from "expo-router";
import type { Agent } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { AgentForm, type AgentValues } from "@/components/agent-form";
import { Button, Card, LinkText, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";

export default function EditAgent() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { api } = useSession();
  const [agent, setAgent] = useState<Agent | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .GET("/api/v1/agents/{agent_id}", { params: { path: { agent_id: id } } })
      .then(({ data, error: e }) => (data ? setAgent(data) : setError(errorMessage((e as { code?: string })?.code))))
      .catch(() => setError(errorMessage("network")));
  }, [api, id]);

  async function save(v: AgentValues) {
    try {
      const { data, error: e } = await api.PATCH("/api/v1/agents/{agent_id}", { params: { path: { agent_id: id } }, body: { ...v, clear_budget: false } });
      if (!data) return errorMessage((e as { code?: string })?.code);
      setAgent(data);
      return null;
    } catch {
      return errorMessage("network");
    }
  }

  async function remove() {
    const { response } = await api.DELETE("/api/v1/agents/{agent_id}", { params: { path: { agent_id: id } } });
    if (response.status === 204) router.back();
    else setError(errorMessage(response.status === 403 ? "forbidden" : undefined));
  }

  return (
    <Screen>
      <Text accessibilityRole="link" onPress={() => router.back()}>
        <LinkText>‹ {t("agents.title")}</LinkText>
      </Text>
      <Message error={error} />
      {agent ? (
        <>
          <Title>{`${agent.avatar} ${agent.name}`}</Title>
          <Muted>{agent.description}</Muted>
          <Card>
            <AgentForm
              key={agent.instructions_version}
              version={agent.instructions_version}
              initial={{ name: agent.name, avatar: agent.avatar, domain: agent.domain, description: agent.description, instructions: agent.instructions, autonomy_level: agent.autonomy_level as AgentValues["autonomy_level"] }}
              submitLabel={t("agents.save")}
              onSubmit={save}
            />
          </Card>
          <Muted>{t("agents.deleteConfirm")}</Muted>
          <Button variant="ghost" title={t("agents.delete")} onPress={() => void remove()} />
        </>
      ) : !error ? (
        <Muted>{t("common.loading")}</Muted>
      ) : null}
    </Screen>
  );
}
