import path from "node:path";
import type { NextConfig } from "next";

// NEXT_OUTPUT=standalone : serveur autonome pour l'image Docker de test en ligne
const standalone = process.env.NEXT_OUTPUT === "standalone";

const nextConfig: NextConfig = {
  transpilePackages: ["@aion/api-client", "@aion/i18n", "@aion/ui-tokens"],
  poweredByHeader: false,
  ...(standalone && {
    output: "standalone" as const,
    outputFileTracingRoot: path.resolve(process.cwd(), "../.."),
  }),
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
