/** Un seul fichier, livré avec l'intégration et chargé par Home Assistant sans rien installer. */
import { build } from "esbuild";

await build({
  entryPoints: [new URL("../src/card.ts", import.meta.url).pathname],
  outfile: new URL("../../custom_components/openpaperless/www/openpaperless-card.js", import.meta.url).pathname,
  bundle: true,
  format: "esm",
  target: "es2022",
  minify: true,
  legalComments: "eof",
  logLevel: "warning",
});
