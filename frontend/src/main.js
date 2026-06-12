import { createApp } from "vue";
import dayjs from "dayjs";
import "dayjs/locale/zh-cn";
import "element-plus/es/components/loading/style/css";
import "element-plus/es/components/message/style/css";
import "element-plus/es/components/message-box/style/css";
import "element-plus/es/components/notification/style/css";
import App from "./App.vue";
import router from "./router";

dayjs.locale("zh-cn");

createApp(App).use(router).mount("#app");
