import { t, type MessageKey } from "@aion/i18n";
import { Card, Muted, Screen, Title } from "./ui";

export function ComingSoon({ label, sprint }: { label: MessageKey; sprint: number }) {
  return (
    <Screen>
      <Title>{t(label)}</Title>
      <Card title={t("soon.title")}>
        <Muted>{t("soon.body", { sprint })}</Muted>
      </Card>
    </Screen>
  );
}
