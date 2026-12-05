// Lance l'application en mode démonstration (sans serveur), sous Windows comme sous macOS ou Linux.
const { spawnSync } = require("node:child_process");
const r = spawnSync("npx", ["expo", "start", ...process.argv.slice(2)], {
  stdio: "inherit",
  shell: true,
  env: { ...process.env, EXPO_PUBLIC_DEMO: "1" },
});
process.exit(r.status ?? 1);
