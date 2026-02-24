import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [svelte()],
  resolve: {
    // Force the browser build of Svelte 5 (not the SSR/server build).
    // Without this, Vite resolves Svelte's package.json "exports" using the
    // default "node" condition, which picks the server bundle and causes
    // `mount() is not available on the server` at runtime.
    conditions: ["browser"],
  },
  build: {
    outDir: "../addon/anki_short_story/templates/settings",
    emptyOutDir: false,
    // Build as a library bundle (no HTML emitted)
    lib: {
      entry: "src/main.js",
      name: "PromptTabUI",
      fileName: "prompt_tab_bundle",
      formats: ["iife"],
    },
    rollupOptions: {
      output: {
        entryFileNames: "prompt_tab_bundle.js",
        assetFileNames: "prompt_tab_bundle.[ext]",
      },
    },
  },
});
