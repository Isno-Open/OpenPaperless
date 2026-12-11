/**
 * Engendre src/types.generated.ts depuis le schéma des attributs, sa définition unique
 * (custom_components/openpaperless/attributes.schema.json). Jamais recopiés à la main : des
 * types recopiés dérivent en silence, et le compilateur donnerait une assurance fausse.
 */
import { readFile, writeFile } from "node:fs/promises";
import { compile, type JSONSchema } from "json-schema-to-typescript";

const SCHEMA = new URL("../../custom_components/openpaperless/attributes.schema.json", import.meta.url);
const OUT = new URL("../src/types.generated.ts", import.meta.url);

const schema: JSONSchema = JSON.parse(await readFile(SCHEMA, "utf8"));
const banner = "/* Engendré par scripts/gen-types.ts depuis attributes.schema.json : ne pas modifier. */";
const ts = await compile(schema, "LedgerAttributes", { bannerComment: banner, additionalProperties: false });
await writeFile(OUT, ts);
