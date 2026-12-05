import { router, useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { errorMessage, t } from "@aion/i18n";
import { Button, Field, Message, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";

export default function Mfa() {
  const { verifyMfa } = useSession();
  const { jeton } = useLocalSearchParams<{ jeton?: string }>();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    if (!jeton) return router.replace("/connexion");
    setLoading(true);
    const r = await verifyMfa(jeton, code.trim());
    setLoading(false);
    if (!r.ok) setError(errorMessage(r.code));
  }

  return (
    <Screen>
      <Title>{t("auth.mfaTitle")}</Title>
      <Message error={error} />
      <Field label={t("auth.mfaCode")} value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} autoComplete="one-time-code" textContentType="oneTimeCode" />
      <Button title={t("auth.mfaSubmit")} onPress={submit} loading={loading} />
      <Button title={t("auth.backToLogin")} variant="ghost" onPress={() => router.replace("/connexion")} />
    </Screen>
  );
}
