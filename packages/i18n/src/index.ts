import { fr, type MessageKey } from "./fr";

export type { MessageKey };
export type Locale = "fr";

const dictionaries: Record<Locale, Record<MessageKey, string>> = { fr };

/** Traduit une clé ; `{nom}` est remplacé par vars.nom. */
export function t(key: MessageKey, vars?: Record<string, string | number>, locale: Locale = "fr") {
  const template = dictionaries[locale][key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars?.[name] ?? `{${name}}`));
}

/** Message lisible pour un code d'erreur de l'API (champ `code` des réponses problem+json). */
export function errorMessage(code: string | undefined, locale: Locale = "fr") {
  const key = `error.${code}` as MessageKey;
  return key in dictionaries[locale] ? t(key, undefined, locale) : t("error.generic", undefined, locale);
}

export function formatDate(date: Date, timeZone: string, locale: Locale = "fr") {
  return new Intl.DateTimeFormat(locale, {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone,
  }).format(date);
}
