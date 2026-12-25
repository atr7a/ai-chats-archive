import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://atr7a.github.io",
  base: "/ai-chats-archive",
  output: "static",
  build: { assets: "_assets" },
  trailingSlash: "always",
});
