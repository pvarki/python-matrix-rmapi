import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { federation } from "@module-federation/vite";
import path from "path";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(() => {
  return {
    server: {
      fs: {
        allow: [".", "../shared"],
      },
      proxy: {
        "/ui/matrix": {
          target: "http://localhost:4174",
          rewrite: (path) => path.replace(/^\/ui\/matrix/, ""),
        },
      },
    },
    build: {
      target: "chrome89",
      emptyOutDir: true,
      rollupOptions: {
        preserveEntrySignatures: "exports-only",
      },
    },
    plugins: [
      federation({
        filename: "remoteEntry.js",
        name: "matrix-integration",
        exposes: {
          "./remote-ui": "./src/App.tsx",
        },
        remotes: {},
        shared: {
          react: { singleton: true },
          i18next: { singleton: true },
          "react-i18next": { singleton: true },
          "@tanstack/react-router": { singleton: true },
        },
        dts: false,
      }),
      react(),
      tailwindcss(),
    ],
    resolve: {
      alias: { "@": path.resolve(__dirname, "./src") },
    },
    define: {
      __USE_GLOBAL_CSS__: JSON.stringify(
        process.env.VITE_USE_GLOBAL_CSS === "true",
      ),
    },
  };
});
