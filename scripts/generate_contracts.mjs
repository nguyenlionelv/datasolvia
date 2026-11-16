import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
const root = fileURLToPath(new URL("../", import.meta.url));
const source = path.join(root, "packages/contracts/openapi.json");
if (!existsSync(source)) throw new Error("Xuất OpenAPI trước theo scripts/README.md.");
const command = process.platform === "win32" ? "pnpm.cmd" : "pnpm";
const result = spawnSync(command, [
  "--package=openapi-typescript@7", "dlx", "openapi-typescript",
  "packages/contracts/openapi.json", "--output", "packages/contracts/src/generated.ts",
], { cwd: root, stdio: "inherit", shell: process.platform === "win32" });
process.exitCode = result.status ?? 1;
