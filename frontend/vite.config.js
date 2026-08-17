import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import Components from "unplugin-vue-components/vite";
import { ElementPlusResolver } from "unplugin-vue-components/resolvers";

function normalizeModuleId(id) {
  return id.replaceAll("\\", "/");
}

export default defineConfig({
  plugins: [
    vue(),
    Components({
      dts: false,
      directives: true,
      resolvers: [
        ElementPlusResolver({
          importStyle: "css"
        })
      ]
    })
  ],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) {
            return;
          }
          const normalizedId = normalizeModuleId(id);
          if (normalizedId.includes("node_modules/@element-plus/icons-vue/")) {
            return "icon-vendor";
          }
          if (normalizedId.includes("node_modules/vue/") || normalizedId.includes("node_modules/@vue/")) {
            return "vue-vendor";
          }
          if (normalizedId.includes("node_modules/axios/")) {
            return "http-vendor";
          }
          if (normalizedId.includes("node_modules/dayjs/")) {
            return "date-vendor";
          }
          if (
            normalizedId.includes("node_modules/@floating-ui/")
            || normalizedId.includes("node_modules/@popperjs/")
            || normalizedId.includes("node_modules/async-validator/")
            || normalizedId.includes("node_modules/lodash-unified/")
            || normalizedId.includes("node_modules/normalize-wheel-es/")
            || normalizedId.includes("node_modules/memoize-one/")
            || normalizedId.includes("node_modules/@ctrl/tinycolor/")
          ) {
            return "ui-utils-vendor";
          }
          if (normalizedId.includes("node_modules/element-plus/")) {
            return "ui-vendor";
          }
          return "vendor";
        }
      }
    }
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
    watch: { usePolling: true, interval: 1000 },
    allowedHosts: [
      "coschi.dstmediagroup.com",
      "192.168.50.143",
      "localhost",
      "127.0.0.1"
    ]
  }
});
