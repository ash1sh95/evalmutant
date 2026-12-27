// A local, deterministic assertion only. No provider instance or model call.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

process.env.PROMPTFOO_DISABLE_TELEMETRY = "1";
process.env.PROMPTFOO_DISABLE_UPDATE = "1";
const root = dirname(createRequire(import.meta.url).resolve("promptfoo"));
const pkg = JSON.parse(readFileSync(join(root, "../../package.json"), "utf8"));
const { assertions } = await import("promptfoo");
const input = JSON.parse(readFileSync(0, "utf8"));
if (input.format !== "evalmutant.parity/1") throw Error("Unsupported probe format");
const rows = [];
for (const { id, expected, output } of input.probes) {
  const votes = [];
  for (let i = 0; i < 2; i++) {
    try {
      const result = await assertions.runAssertion({
        assertion: {type: "equals", value: JSON.parse(expected)},
        test: {},
        providerResponse: {output},
      });
      votes.push(typeof result.pass === "boolean" && !result.error ? result.pass : null);
    } catch {
      votes.push(null);
    }
  }
  rows.push({ id, votes });
}
console.log(JSON.stringify({
  format: input.format, suite: input.suite,
  grader: "promptfoo@" + pkg.version + "/equals", rows,
}, null, 2));
