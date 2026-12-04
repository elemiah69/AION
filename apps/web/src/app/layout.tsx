import type { Metadata, Viewport } from "next";
import { cssVariables, fonts } from "@aion/ui-tokens";
import { t } from "@aion/i18n";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: t("app.name"), template: `%s · ${t("app.name")}` },
  description: t("app.tagline"),
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F6F7FB" },
    { media: "(prefers-color-scheme: dark)", color: "#0B0D14" },
  ],
};

const toCss = (vars: Record<string, string>) =>
  Object.entries(vars)
    .map(([k, v]) => `${k}:${v};`)
    .join("");

// Thèmes clair et sombre générés depuis les tokens partagés (même source que le mobile).
const themeCss =
  `:root{${toCss(cssVariables("light"))}--aion-font-heading:"${fonts.heading}",system-ui,sans-serif;--aion-font-body:"${fonts.body}",system-ui,sans-serif;}` +
  `@media (prefers-color-scheme: dark){:root{${toCss(cssVariables("dark"))}}}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap"
        />
        <style dangerouslySetInnerHTML={{ __html: themeCss }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
