// Turns collector.js into a `javascript:` bookmarklet URL (written to dist/bookmarklet.txt).
// Usage: node collector/build_bookmarklet.mjs
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "collector.js"), "utf8");

// Strip full-line // comments and blank lines; keep everything else verbatim (no minifier dependency).
const code = src
  .split("\n")
  .filter((l) => !/^\s*\/\//.test(l) && l.trim() !== "")
  .map((l) => l.trim())
  .join("\n");

const url = "javascript:" + encodeURIComponent(code);
const out = join(here, "..", "dist");
mkdirSync(out, { recursive: true });
writeFileSync(join(out, "bookmarklet.txt"), url + "\n");
console.log(`wrote dist/bookmarklet.txt (${url.length} chars)`);
