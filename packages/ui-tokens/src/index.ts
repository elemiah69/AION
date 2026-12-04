/**
 * Design tokens AION, partagés par le Web et le mobile.
 * Contrastes vérifiés : texte secondaire ≥ 4,5:1 sur la surface dans les deux thèmes.
 */

export const palette = {
  light: {
    background: "#F6F7FB",
    surface: "#FFFFFF",
    surfaceMuted: "#F0F1F5",
    border: "#E4E7EF",
    text: "#0F1222",
    textMuted: "#5B6175",
    accent: "#4B4BD8",
    accentHover: "#3636B0",
    accentSoft: "#EEEEFC",
    onAccent: "#FFFFFF",
    hero: "#14162B",
    success: "#0F7B5F",
    successSoft: "#E3F4EE",
    warning: "#9A4A08",
    warningSoft: "#FFF6E8",
    danger: "#C62D3A",
    dangerSoft: "#FDECEE",
  },
  dark: {
    background: "#0B0D14",
    surface: "#141826",
    surfaceMuted: "#1C2030",
    border: "#262B3D",
    text: "#F2F4FA",
    textMuted: "#A3A9BC",
    accent: "#8B8BFF",
    accentHover: "#A9A9FF",
    accentSoft: "#1C1F38",
    onAccent: "#0B0D14",
    hero: "#1C1F38",
    success: "#4CC9A0",
    successSoft: "#11281F",
    warning: "#F3C77A",
    warningSoft: "#2A2112",
    danger: "#FF7A85",
    dangerSoft: "#2E1418",
  },
} as const;

export type ThemeName = keyof typeof palette;
export type ColorToken = keyof (typeof palette)["light"];

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 20, xxl: 28, xxxl: 40 } as const;
export const radius = { sm: 8, md: 12, lg: 16, xl: 20, pill: 999 } as const;

export const fonts = {
  heading: "Space Grotesk",
  body: "Inter",
} as const;

export const fontSize = { xs: 12, sm: 13, md: 15, lg: 18, xl: 22, xxl: 26, display: 34 } as const;

/** Cible tactile minimale (WCAG / recommandations iOS et Android). */
export const minTouchTarget = 44;

/** Variables CSS pour le Web : `--aion-<token>`. */
export function cssVariables(theme: ThemeName): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [name, value] of Object.entries(palette[theme])) {
    vars[`--aion-${name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`] = value;
  }
  return vars;
}
