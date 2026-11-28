import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
const root = fileURLToPath(new URL("../", import.meta.url));
const command = process.platform === "win32" ? "pnpm.cmd" : "pnpm";
const sources = [
  ["packages/contracts/openapi.json", "packages/contracts/src/generated.ts"],
  ["packages/contracts/sys-03.openapi.json", "packages/contracts/src/sys-03.generated.ts"],
];

for (const [source, destination] of sources) {
  if (!existsSync(path.join(root, source))) {
    throw new Error(`Không tìm thấy nguồn OpenAPI: ${source}`);
  }

  const result = spawnSync(command, [
    "exec", "openapi-typescript", source, "--output", destination,
  ], { cwd: root, stdio: "inherit", shell: process.platform === "win32" });

  if (result.status !== 0) {
    process.exitCode = result.status ?? 1;
    break;
  }
}
