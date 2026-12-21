import { adapterOas } from "@kubb/adapter-oas";
import { parserTs } from "@kubb/parser-ts";
import { pluginFetch } from "@kubb/plugin-fetch";
import { pluginTs } from "@kubb/plugin-ts";
import { pluginZod } from "@kubb/plugin-zod";
import { defineConfig } from "kubb/config";

export default defineConfig({
    input: "./openapi.json",
    output: { path: "./src/gen", clean: true, format: "oxfmt" },
    adapter: adapterOas(),
    parsers: [parserTs({ extension: { ".ts": ".ts" } })],
    plugins: [
        pluginTs({ output: { path: "types.ts" }, enum: { type: "inlineLiteral" } }),
        pluginZod({ output: { path: "zod.ts" } }),
        pluginFetch({ output: { path: "sdk.ts" }, returnType: "data" }),
    ],
});
