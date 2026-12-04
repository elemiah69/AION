import type { MessageKey } from "@aion/i18n";

/** Navigation principale ; `sprint` indique quand l'espace devient fonctionnel. */
export const NAV: { href: string; label: MessageKey; sprint?: number }[] = [
  { href: "/", label: "nav.home" },
  { href: "/assistant", label: "nav.assistant", sprint: 4 },
  { href: "/agents", label: "nav.agents", sprint: 4 },
  { href: "/automatisations", label: "nav.automations", sprint: 6 },
  { href: "/connexions", label: "nav.connections", sprint: 5 },
  { href: "/agenda", label: "nav.calendar", sprint: 5 },
  { href: "/documents", label: "nav.documents", sprint: 7 },
  { href: "/notifications", label: "nav.notifications", sprint: 6 },
  { href: "/rapports", label: "nav.reports", sprint: 8 },
  { href: "/parametres", label: "nav.settings" },
];
