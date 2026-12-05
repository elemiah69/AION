// Lance l'application en mode démonstration (sans serveur), sous Windows comme sous macOS ou Linux.
// On exécute directement la CLI d'Expo avec Node, sans passer par un shell : aucun problème de
// guillemets sous PowerShell ou cmd.exe.
const { spawnSync } = require("node:child_process");
const path = require("node:path");

const cli = require.resolve("expo/bin/cli", { paths: [path.join(__dirname, "..")] });
const r = spawnSync(process.execPath, [cli, "start", ...process.argv.slice(2)], {
  stdio: "inherit",
  cwd: path.join(__dirname, ".."),
  env: { ...process.env, EXPO_PUBLIC_DEMO: "1" },
});
if (r.error) console.error(r.error.message);
process.exit(r.status ?? 1);
