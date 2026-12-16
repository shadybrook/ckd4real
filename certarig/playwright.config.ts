import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const baseURL = "http://127.0.0.1:18765";
export default defineConfig({
  testMatch: "workbench.spec.ts",
  use: { baseURL },
  webServer: {
    command: "uv run uvicorn server:app --host 127.0.0.1 --port 18765",
    url: baseURL,
    env: {
      CERTARIG_DB: join(
        mkdtempSync(join(tmpdir(), "certarig-")),
        "test.sqlite",
      ),
    },
  },
});
