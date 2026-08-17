import { createRouter, createWebHistory } from "vue-router";

import { getToken, hasAnyRole } from "./utils/auth";

const LoginPage = () => import("./views/LoginPage.vue");
const DashboardPage = () => import("./views/DashboardPage.vue");
const OrderListPage = () => import("./views/OrderListPage.vue");
const InventoryPage = () => import("./views/InventoryPage.vue");
const NotificationPage = () => import("./views/NotificationPage.vue");
const BasicSettingsPage = () => import("./views/BasicSettingsPage.vue");
const SystemSettingsPage = () => import("./views/SystemSettingsPage.vue");
const UserManagementPage = () => import("./views/UserManagementPage.vue");

const routes = [
  {
    path: "/",
    redirect: "/dashboard"
  },
  {
    path: "/login",
    name: "login",
    component: LoginPage,
    meta: { public: true }
  },
  {
    path: "/dashboard",
    name: "dashboard",
    component: DashboardPage
  },
  {
    path: "/orders",
    name: "orders",
    component: OrderListPage
  },
  {
    path: "/inventory",
    redirect: "/inventory/total"
  },
  {
    path: "/inventory/total",
    name: "inventory",
    component: InventoryPage,
    meta: { roles: ["admin", "purchaser", "user"] }
  },
  {
    path: "/inventory/mine",
    name: "my-inventory",
    component: InventoryPage,
    meta: { roles: ["user"] }
  },
  {
    path: "/notifications",
    name: "notifications",
    component: NotificationPage
  },
  {
    path: "/settings/basic",
    name: "basic-settings",
    component: BasicSettingsPage,
    meta: { roles: ["admin", "purchaser"] }
  },
  {
    path: "/settings/system",
    name: "system-settings",
    component: SystemSettingsPage,
    meta: { roles: ["admin", "purchaser"] }
  },
  {
    path: "/settings/users",
    name: "user-management",
    component: UserManagementPage,
    meta: { roles: ["admin"] }
  }
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

router.beforeEach((to) => {
  if (to.meta.public) {
    return true;
  }

  if (!getToken()) {
    return { path: "/login", query: { redirect: to.fullPath } };
  }

  if (to.meta.roles && !hasAnyRole(to.meta.roles)) {
    return { path: "/orders" };
  }

  return true;
});

export default router;
