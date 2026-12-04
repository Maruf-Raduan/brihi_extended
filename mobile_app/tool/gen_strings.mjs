import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// tool/ -> mobile_app/ -> repo root
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
function load(file, marker) {
  const src = fs.readFileSync(`${root}/web_frontend/src/lib/${file}`, "utf8");
  const start = src.indexOf(marker);
  const body = src.slice(src.indexOf("{", start));
  const end = body.lastIndexOf("}");
  return Function(`"use strict"; return (${body.slice(0, end + 1)});`)();
}
const en = load("i18n-en.ts", "export const en");
const bn = load("i18n-bn.ts", "export const bn");
const esc = (s) => s.replaceAll("\\", "\\\\").replaceAll("'", "\\'").replaceAll("$", "\\$").replaceAll("\n", "\\n");
function emit(name, doc, dict) {
  const lines = Object.entries(dict).map(([k, v]) => `  '${esc(k)}': '${esc(v)}',`);
  return `/// ${doc}\nconst Map<String, String> ${name} = {\n${lines.join("\n")}\n};\n`;
}
const missing = Object.keys(en).filter((k) => !(k in bn));
if (missing.length) throw new Error("missing bn: " + missing);
fs.writeFileSync(`${root}/mobile_app/lib/core/i18n/strings_en.dart`, emit("stringsEn", "English UI strings.", en));
fs.writeFileSync(`${root}/mobile_app/lib/core/i18n/strings_bn.dart`, emit("stringsBn", "Bangla UI strings (default language).", bn));
console.log(Object.keys(en).length, "keys");
