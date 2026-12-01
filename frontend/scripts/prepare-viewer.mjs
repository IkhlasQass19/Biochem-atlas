import { copyFile, mkdir } from "node:fs/promises";
import { resolve } from "node:path";
const target = resolve("public/vendor");
await mkdir(target, { recursive: true });
await copyFile(
  resolve("node_modules/3dmol/build/3Dmol-min.js"),
  resolve(target, "3Dmol-min.js"),
);
await copyFile(
  resolve("node_modules/3dmol/LICENSE"),
  resolve(target, "3Dmol-LICENSE.txt"),
);
