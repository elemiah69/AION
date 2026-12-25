import { useState } from "react";
import { Text, View } from "react-native";
import { errorMessage, t } from "@aion/i18n";
import { fontSize, spacing } from "@aion/ui-tokens";
import { Button, Card, Field, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

const LATER = [
  ["nav.automations", 6],
  ["nav.documents", 7],
  ["nav.reports", 8],
] as const;

/** Onglet « Plus » : profil, déconnexion et espaces à venir. */
export default function More() {
  const { me, api, reloadMe, logout } = useSession();
  const c = useTheme();
  const [name, setName] = useState(me?.display_name ?? "");
  const [msg, setMsg] = useState<{ error?: string; success?: string }>({});
  const [saving, setSaving] = useState(false);
  if (!me) return null;

  async function save() {
    setSaving(true);
    try {
      const { data, error, response } = await api.PATCH("/api/v1/me", { body: { display_name: name.trim() } });
      if (data) {
        await reloadMe();
        setMsg({ success: t("profile.saved") });
      } else {
        setMsg({ error: errorMessage((error as { code?: string } | undefined)?.code ?? String(response.status)) });
      }
    } catch {
      setMsg({ error: errorMessage("network") });
    }
    setSaving(false);
  }

  return (
    <Screen>
      <Title>{t("profile.title")}</Title>
      <Muted>{me.email}</Muted>
      <Card>
        <Message error={msg.error} success={msg.success} />
        <Field label={t("auth.displayName")} value={name} onChangeText={setName} />
        <Muted>{`${t("profile.timezone")} : ${me.timezone}`}</Muted>
        <Muted>{`${t("profile.mfa")} : ${me.mfa_enabled ? t("profile.mfaOn") : t("profile.mfaOff")}`}</Muted>
        <Button title={t("profile.save")} onPress={save} loading={saving} />
      </Card>
      <Card title={t("nav.connections")}>
        <Muted>{t("connections.mobileHint")}</Muted>
      </Card>
      <Card title={t("soon.title")}>
        {LATER.map(([label, sprint]) => (
          <View key={label} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: spacing.xs }}>
            <Text style={{ color: c.text, fontSize: fontSize.md }}>{t(label)}</Text>
            <Text style={{ color: c.textMuted, fontSize: fontSize.sm }}>{`Sprint ${sprint}`}</Text>
          </View>
        ))}
      </Card>
      <Button title={t("auth.logout")} variant="ghost" onPress={logout} />
    </Screen>
  );
}
