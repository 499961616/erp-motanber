<template>
  <div class="layout-shell" :class="{ 'layout-shell--sidebar-collapsed': sidebarCollapsed }">
    <aside class="sidebar" :class="{ 'sidebar--collapsed': sidebarCollapsed }">
      <div class="sidebar__brand">
        <div class="sidebar__brand-mark">
          <span></span>
        </div>
        <div>
          <strong>物流管理系统</strong>
          <p>Logistics Console</p>
        </div>
      </div>

      <nav class="sidebar__nav">
        <router-link class="sidebar__link" to="/dashboard">
          <span class="sidebar__link-icon">监</span>
          <span>监控面板</span>
        </router-link>
        <router-link class="sidebar__link" to="/orders">
          <span class="sidebar__link-icon">订</span>
          <span>订单列表</span>
        </router-link>
        <router-link
          v-if="canViewInventory"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'inventory' }"
          to="/inventory"
        >
          <span class="sidebar__link-icon">库</span>
          <span>库存管理</span>
        </router-link>
        <router-link
          v-if="canManageSettings"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'basic-settings' }"
          to="/settings/basic"
        >
          <span class="sidebar__link-icon">基</span>
          <span>产品管理</span>
        </router-link>
        <router-link
          v-if="canManageSettings"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'system-settings' }"
          to="/settings/system"
        >
          <span class="sidebar__link-icon">API</span>
          <span>系统设置</span>
        </router-link>
        <router-link class="sidebar__link" to="/notifications">
          <span class="sidebar__link-icon">信</span>
          <span>站内消息</span>
        </router-link>
        <router-link v-if="isAdmin" class="sidebar__link" to="/settings/users">
          <span class="sidebar__link-icon">账</span>
          <span>账号管理</span>
        </router-link>
      </nav>

      <button class="sidebar__footer" type="button" @click="handleLogout">
        退出登录
      </button>
    </aside>

    <main class="main">
      <header class="topbar" :class="{ 'topbar--compact': isDashboardRoute }">
        <div class="topbar__left">
          <button
            class="topbar__toggle"
            type="button"
            :aria-label="sidebarCollapsed ? '展开左侧菜单' : '隐藏左侧菜单'"
            @click="toggleSidebar"
          >
            <span class="topbar__toggle-bar"></span>
            <span class="topbar__toggle-bar"></span>
            <span class="topbar__toggle-bar"></span>
          </button>

          <div class="topbar__intro">
            <p class="topbar__crumb">{{ breadcrumb }}</p>
            <h1 v-if="pageHeading && !isDashboardRoute">{{ pageHeading }}</h1>
          </div>
        </div>

        <div class="topbar__actions">
          <button class="topbar__notice" type="button" @click="goToNotifications">
            <el-icon class="topbar__notice-icon"><Bell /></el-icon>
            <span
              class="topbar__notice-count"
              :class="{ 'is-unread': unreadCount > 0 }"
            >
              {{ unreadCount }}
            </span>
          </button>

          <el-dropdown trigger="click" @command="handleUserCommand">
            <button class="topbar__user topbar__user-trigger" type="button">
              <div class="topbar__avatar">{{ userInitial }}</div>
              <div>
                <strong>{{ user?.real_name || user?.username || "系统用户" }}</strong>
                <p>{{ userRoleLabel }}</p>
              </div>
              <el-icon class="topbar__user-arrow"><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="password">修改密码</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <section class="content">
        <slot />
      </section>
    </main>
  </div>

  <el-dialog v-model="passwordDialog.visible" title="修改密码" width="460px">
    <el-form :model="passwordDialog" label-width="100px">
      <el-form-item label="登录账号">
        <el-input :model-value="user?.username || '-'" disabled />
      </el-form-item>
      <el-form-item label="旧密码">
        <el-input
          v-model.trim="passwordDialog.oldPassword"
          type="password"
          show-password
          placeholder="请输入旧密码"
        />
      </el-form-item>
      <el-form-item label="新密码">
        <el-input
          v-model.trim="passwordDialog.newPassword"
          type="password"
          show-password
          placeholder="请输入新密码"
        />
      </el-form-item>
      <el-form-item label="确认新密码">
        <el-input
          v-model.trim="passwordDialog.confirmPassword"
          type="password"
          show-password
          placeholder="请再次输入新密码"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="passwordDialog.visible = false">取消</el-button>
      <el-button type="primary" :loading="passwordSaving" @click="submitPasswordDialog">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { ArrowDown, Bell } from "@element-plus/icons-vue";

import { getNotifications, NOTIFICATION_CHANGED_EVENT } from "../api/notification";
import { changeCurrentUserPassword } from "../api/user";
import { clearAuth, getCurrentUser, hasAnyRole } from "../utils/auth";

const route = useRoute();
const router = useRouter();
const user = getCurrentUser();
const canViewInventory = hasAnyRole(["admin", "purchaser", "user"]);
const canManageSettings = hasAnyRole(["admin", "purchaser"]);
const isAdmin = hasAnyRole(["admin"]);
const isDashboardRoute = computed(() => route.name === "dashboard");
const passwordSaving = ref(false);
const unreadCount = ref(0);
const sidebarCollapsed = ref(false);

const passwordDialog = reactive({
  visible: false,
  oldPassword: "",
  newPassword: "",
  confirmPassword: ""
});

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value;
  window.localStorage.setItem("layout-sidebar-collapsed", sidebarCollapsed.value ? "1" : "0");
}

const pageHeading = computed(() => {
  if (route.name === "dashboard") {
    return "业务监控总览";
  }
  if (route.name === "inventory") {
    return "库存管理";
  }
  if (route.name === "orders") {
    return "订单列表";
  }
  if (route.name === "basic-settings") {
    return "基础设置";
  }
  if (route.name === "system-settings") {
    return "系统设置";
  }
  if (route.name === "notifications") {
    return "站内消息";
  }
  if (route.name === "user-management") {
    return "账号管理";
  }
  return "物流工作台";
});

const breadcrumb = computed(() => {
  if (route.name === "dashboard") {
    return "工作台 / 监控面板";
  }
  if (route.name === "inventory") {
    return "工作台 / 库存管理";
  }
  if (route.name === "basic-settings") {
    return "基础设置 / 产品与业务配置";
  }
  if (route.name === "system-settings") {
    return "系统设置 / 快递设置";
  }
  if (route.name === "orders") {
    return "主菜单 / 订单列表";
  }
  if (route.name === "notifications") {
    return "工作台 / 站内消息";
  }
  if (route.name === "user-management") {
    return "工作台 / 账号管理";
  }
  return "物流控制台";
});

const userInitial = computed(() => {
  const name = user?.real_name || user?.username || "管理员";
  return name.slice(0, 1).toUpperCase();
});

const userRoleLabel = computed(() => {
  if (user?.roles?.includes("admin")) {
    return "系统管理员";
  }
  if (user?.roles?.includes("purchaser")) {
    return "采购运营";
  }
  return "业务成员";
});

function handleLogout() {
  clearAuth();
  router.push("/login");
}

function goToNotifications() {
  router.push("/notifications");
}

function handleUserCommand(command) {
  if (command === "password") {
    passwordDialog.visible = true;
    passwordDialog.oldPassword = "";
    passwordDialog.newPassword = "";
    passwordDialog.confirmPassword = "";
    return;
  }
  if (command === "logout") {
    handleLogout();
  }
}

async function submitPasswordDialog() {
  if (!passwordDialog.oldPassword) {
    ElMessage.warning("请输入旧密码");
    return;
  }
  if (!passwordDialog.newPassword) {
    ElMessage.warning("请输入新密码");
    return;
  }
  if (passwordDialog.newPassword.length < 6) {
    ElMessage.warning("新密码长度不能少于 6 位");
    return;
  }
  if (!passwordDialog.confirmPassword) {
    ElMessage.warning("请再次输入新密码");
    return;
  }
  if (passwordDialog.newPassword !== passwordDialog.confirmPassword) {
    ElMessage.warning("两次输入的新密码不一致");
    return;
  }
  if (passwordDialog.oldPassword === passwordDialog.newPassword) {
    ElMessage.warning("新密码不能与旧密码相同");
    return;
  }

  if (!user?.id) {
    ElMessage.error("未获取到当前用户信息，请重新登录后再试");
    return;
  }

  passwordSaving.value = true;
  try {
    await changeCurrentUserPassword({
      old_password: passwordDialog.oldPassword,
      new_password: passwordDialog.newPassword
    });
    ElMessage.success("密码修改成功，请使用新密码重新登录");
    passwordDialog.visible = false;
    handleLogout();
  } finally {
    passwordSaving.value = false;
  }
}

async function fetchUnreadCount() {
  try {
    const response = await getNotifications({
      page: 1,
      page_size: 1
    });
    unreadCount.value = Number(response.unread_total || 0);
  } catch {
    unreadCount.value = 0;
  }
}

onMounted(() => {
  sidebarCollapsed.value = window.localStorage.getItem("layout-sidebar-collapsed") === "1";
  fetchUnreadCount();
  window.addEventListener(NOTIFICATION_CHANGED_EVENT, fetchUnreadCount);
});

onBeforeUnmount(() => {
  window.removeEventListener(NOTIFICATION_CHANGED_EVENT, fetchUnreadCount);
});

watch(
  () => route.fullPath,
  () => {
    fetchUnreadCount();
  }
);
</script>

<style scoped>
.layout-shell {
  --sidebar-width: 260px;
}

.layout-shell {
  min-height: 100vh;
  overflow-x: hidden;
  background:
    radial-gradient(circle at top left, rgba(55, 135, 255, 0.14), transparent 24%),
    radial-gradient(circle at top right, rgba(117, 190, 255, 0.12), transparent 20%),
    linear-gradient(180deg, #f5f8fe 0%, #eef3fb 100%);
}

.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  width: var(--sidebar-width);
  box-sizing: border-box;
  height: 100vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 22px 16px 18px;
  background:
    linear-gradient(180deg, rgba(16, 30, 53, 0.98), rgba(7, 18, 36, 0.98)),
    #0b1628;
  color: #edf4ff;
  box-shadow: inset -1px 0 0 rgba(255, 255, 255, 0.04);
  transition: transform 0.24s ease;
  z-index: 10;
}

.sidebar--collapsed {
  transform: translateX(calc(-1 * var(--sidebar-width)));
}

.sidebar__brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 2px 6px 18px;
}

.sidebar__brand-mark {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #4f9cff, #296dff);
  box-shadow: 0 16px 30px rgba(41, 109, 255, 0.28);
}

.sidebar__brand-mark span {
  width: 18px;
  height: 18px;
  display: block;
  border: 2px solid rgba(255, 255, 255, 0.95);
  border-radius: 4px;
  transform: rotate(45deg);
}

.sidebar__brand strong {
  display: block;
  font-size: 20px;
  line-height: 1.2;
}

.sidebar__brand p {
  margin: 4px 0 0;
  color: rgba(226, 236, 255, 0.72);
  font-size: 13px;
}

.sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 56px;
  padding: 0 14px;
  border-radius: 14px;
  color: rgba(236, 244, 255, 0.9);
  text-decoration: none;
  transition: all 0.2s ease;
  box-sizing: border-box;
}

.sidebar__link:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #ffffff;
}

.sidebar__link.router-link-active,
.sidebar__link.is-current {
  background: linear-gradient(135deg, #2f83ff, #5ca7ff);
  color: #ffffff;
  box-shadow: 0 18px 28px rgba(47, 131, 255, 0.28);
}

.sidebar__link-icon {
  flex: 0 0 28px;
  color: inherit;
  text-align: center;
  font-size: 12px;
  font-weight: 700;
}

.sidebar__footer {
  margin-top: auto;
  min-height: 44px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  color: rgba(238, 245, 255, 0.9);
  cursor: pointer;
}

.main {
  margin-left: var(--sidebar-width);
  width: calc(100% - var(--sidebar-width));
  min-height: 100vh;
  padding: 18px 18px 24px;
  box-sizing: border-box;
  transition: margin-left 0.24s ease, width 0.24s ease;
}

.layout-shell--sidebar-collapsed .main {
  margin-left: 0;
  width: 100%;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 82px;
  margin-bottom: 18px;
  padding: 0 18px 0 22px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(220, 230, 246, 0.85);
  backdrop-filter: blur(18px);
  box-shadow: 0 16px 50px rgba(76, 112, 168, 0.08);
}

.topbar__left {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.topbar--compact {
  min-height: 64px;
}

.topbar__toggle {
  width: 42px;
  height: 42px;
  flex: 0 0 42px;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid #dbe7f8;
  border-radius: 14px;
  background: #f4f8ff;
  cursor: pointer;
  transition: all 0.2s ease;
}

.topbar__toggle:hover {
  background: #edf4ff;
  border-color: #c8daf4;
}

.topbar__toggle-bar {
  width: 16px;
  height: 2px;
  border-radius: 999px;
  background: #4b6b91;
}

.topbar__intro {
  min-width: 0;
}

.topbar__intro h1 {
  margin: 4px 0 0;
  font-size: 28px;
  line-height: 1.2;
  color: #16253a;
}

.topbar__crumb {
  margin: 0;
  color: #75839b;
  font-size: 14px;
}

.topbar__actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.topbar__notice {
  position: relative;
  min-width: 54px;
  height: 40px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 12px;
  border: 1px solid #dbe7f8;
  border-radius: 999px;
  background: #f4f8ff;
  color: #4b6b91;
  font-weight: 700;
  cursor: pointer;
}

.topbar__notice:hover {
  background: #edf4ff;
  border-color: #c8daf4;
}

.topbar__notice-icon {
  font-size: 16px;
}

.topbar__notice-count {
  min-width: 18px;
  line-height: 1;
  text-align: center;
  color: #4b6b91;
}

.topbar__notice-count.is-unread {
  color: #ff4d4f;
}

.topbar__user {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 14px 8px 8px;
  border-radius: 999px;
  background: #f7faff;
  border: 1px solid #e1ebfb;
}

.topbar__user-trigger {
  cursor: pointer;
}

.topbar__user-trigger:hover {
  border-color: #c9ddff;
  background: #f2f7ff;
}

.topbar__user-arrow {
  color: #7f8ca2;
  font-size: 12px;
}

.topbar__avatar {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: linear-gradient(135deg, #7cb8ff, #4f88ff);
  color: #ffffff;
  font-weight: 700;
}

.topbar__user strong {
  display: block;
  color: #1e2c43;
  line-height: 1.1;
}

.topbar__user p {
  margin: 4px 0 0;
  color: #7f8ca2;
  font-size: 12px;
}

.content {
  min-height: calc(100vh - 142px);
}

@media (max-width: 1180px) {
  .sidebar {
    position: static;
    width: auto;
    height: auto;
    overflow-y: visible;
    transform: none;
    gap: 18px;
  }

  .main {
    margin-left: 0;
    width: 100%;
    transition: none;
  }
}

@media (max-width: 760px) {
  .main {
    padding: 12px;
  }

  .topbar {
    flex-direction: column;
    align-items: flex-start;
    padding: 18px;
  }

  .topbar__left {
    width: 100%;
  }

  .topbar__actions {
    width: 100%;
    justify-content: space-between;
  }
}
</style>
