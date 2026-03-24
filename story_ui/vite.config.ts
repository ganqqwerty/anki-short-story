import { svelte } from "@sveltejs/vite-plugin-svelte";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [tailwindcss(), svelte()],
  resolve: {
    // Force the browser build of Svelte 5 (not the SSR/server build).
    conditions: ["browser"],
    alias: {
      $lib: "/src/lib",
    },
  },
  build: {
    outDir: "../addon/anki_short_story/templates/story_svelte",
    emptyOutDir: true,
    lib: {
      entry: "src/main.ts",
      name: "StoryUI",
      fileName: "story_bundle",
      formats: ["iife"],
    },
    rollupOptions: {
      output: {
        entryFileNames: "story_bundle.js",
        assetFileNames: "story_bundle.[ext]",
      },
    },
  },
});
