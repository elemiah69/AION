import { useCallback, useState } from "react";
import { Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { formatDate, t } from "@aion/i18n";
import { fontSize, spacing } from "@aion/ui-tokens";
import { Card, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

/** Accueil : compteurs réels (les missions arrivent au sprint 6), aucune donnée d'exemple. */
export default function Home() {
  const { me, api } = useSession();
  const c = useTheme();
  const [activeAgents, setActiveAgents] = useState(0);
  useFocusEffect(
    useCallback(() => {
      api
        .GET("/api/v1/agents")
        .then(({ data }) => data && setActiveAgents(data.filter((a) => a.is_active).length))
        .catch(() => undefined);
    }, [api]),
  );
  if (!me) return null;
  const kpis = ["home.activeAgents", "home.runningMissions", "home.pendingApprovals"] as const;
  return (
    <Screen>
      <Muted>{formatDate(new Date(), me.timezone)}</Muted>
      <Title>{t("home.greeting", { name: me.display_name.split(" ")[0] ?? me.display_name })}</Title>
      <View style={{ flexDirection: "row", gap: spacing.sm }}>
        {kpis.map((k) => (
          <View key={k} style={{ flex: 1 }}>
            <Card style={{ flex: 1, justifyContent: "space-between" }}>
              <Text style={{ color: c.textMuted, fontSize: fontSize.xs, fontWeight: "600" }}>{t(k)}</Text>
              <Text style={{ color: c.text, fontSize: fontSize.xl, fontWeight: "700" }}>{k === "home.activeAgents" ? activeAgents : 0}</Text>
            </Card>
          </View>
        ))}
      </View>
      <Card title={t("home.briefing")}>
        <Muted>{t("home.briefingEmpty")}</Muted>
      </Card>
      <Card title={t("home.agenda")}>
        <Muted>{t("connections.mobileHint")}</Muted>
      </Card>
    </Screen>
  );
}
