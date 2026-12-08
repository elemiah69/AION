import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { t, type MessageKey } from "@aion/i18n";
import { fontSize, radius, spacing } from "@aion/ui-tokens";
import { Button, Field, Message } from "@/components/ui";
import { useTheme } from "@/lib/theme";

export interface AgentValues {
  name: string;
  avatar: string;
  domain: string;
  description: string;
  instructions: string;
  autonomy_level: 1 | 2 | 3 | 4;
}

export const emptyAgent: AgentValues = { name: "", avatar: "🤖", domain: "", description: "", instructions: "", autonomy_level: 2 };

export function AgentForm({
  initial,
  submitLabel,
  onSubmit,
  version,
}: {
  initial: AgentValues;
  submitLabel: string;
  onSubmit: (v: AgentValues) => Promise<string | null>;
  version?: number;
}) {
  const c = useTheme();
  const [v, setV] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const set = (k: keyof AgentValues) => (text: string) => setV((x) => ({ ...x, [k]: text }));

  async function submit() {
    if (!v.name.trim() || !v.instructions.trim()) return setError(t("error.validation_error"));
    setBusy(true);
    setError(null);
    setSuccess(null);
    const err = await onSubmit({ ...v, name: v.name.trim(), instructions: v.instructions.trim() });
    setBusy(false);
    if (err) setError(err);
    else setSuccess(t("agents.saved"));
  }

  return (
    <View style={{ gap: spacing.md }}>
      <Message error={error} success={success} />
      <View style={{ flexDirection: "row", gap: spacing.md }}>
        <View style={{ width: 90 }}>
          <Field label={t("agents.avatar")} value={v.avatar} onChangeText={set("avatar")} maxLength={16} />
        </View>
        <View style={{ flex: 1 }}>
          <Field label={t("agents.name")} value={v.name} onChangeText={set("name")} maxLength={80} />
        </View>
      </View>
      <Field label={t("agents.domain")} value={v.domain} onChangeText={set("domain")} maxLength={120} />
      <Field label={t("agents.description")} value={v.description} onChangeText={set("description")} maxLength={400} multiline />
      <Field
        label={t("agents.instructions")}
        value={v.instructions}
        onChangeText={set("instructions")}
        multiline
        style={{ minHeight: 140, textAlignVertical: "top", paddingTop: 12, color: c.text, backgroundColor: c.surface, borderColor: c.border, borderWidth: 1, borderRadius: radius.md, paddingHorizontal: 14, fontSize: fontSize.md }}
      />
      {version ? <Text style={{ color: c.textMuted, fontSize: fontSize.xs }}>{t("agents.instructionsHint", { version })}</Text> : null}
      <Text style={{ color: c.text, fontSize: fontSize.sm, fontWeight: "600" }}>{t("agents.autonomy")}</Text>
      {([1, 2, 3, 4] as const).map((n) => (
        <Pressable
          key={n}
          accessibilityRole="radio"
          accessibilityState={{ checked: v.autonomy_level === n }}
          onPress={() => setV((x) => ({ ...x, autonomy_level: n }))}
          style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: v.autonomy_level === n ? c.accent : c.border, backgroundColor: v.autonomy_level === n ? c.accentSoft : c.surface }}
        >
          <Text style={{ color: c.text }}>{t(`agents.autonomy.${n}` as MessageKey)}</Text>
        </Pressable>
      ))}
      <Text style={{ color: c.textMuted, fontSize: fontSize.xs }}>{t("agents.autonomyHint")}</Text>
      <Button title={submitLabel} onPress={() => void submit()} loading={busy} />
    </View>
  );
}
