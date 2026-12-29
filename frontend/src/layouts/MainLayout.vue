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
          <span class="sidebar__link-icon">面</span>
          <span class="sidebar__link-text">监控面板</span>
        </router-link>
        <router-link class="sidebar__link" to="/orders">
          <span class="sidebar__link-icon">单</span>
          <span class="sidebar__link-text">订单列表</span>
        </router-link>
        <router-link
          v-if="canViewFactoryPreorders"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'factory-preorders' }"
          to="/factory-preorders"
        >
          <span class="sidebar__link-icon">备</span>
          <span class="sidebar__link-text">工厂备货预付单</span>
        </router-link>
        <div v-if="showInventoryMenu" class="sidebar__group">
          <button
            class="sidebar__group-title"
            :class="{ 'is-open': inventoryMenuOpen }"
            type="button"
            @click="toggleInventoryMenu"
          >
            <span class="sidebar__link-icon">库</span>
            <span class="sidebar__link-text">库存管理</span>
            <span class="sidebar__group-arrow" aria-hidden="true"></span>
          </button>
          <div v-if="inventoryMenuOpen" class="sidebar__submenu">
            <router-link
              v-if="canViewErpInventory"
              class="sidebar__sublink"
              :class="{ 'is-current': route.name === 'inventory' }"
              to="/inventory/total"
            >
              <span class="sidebar__link-text">ERP库存管理</span>
            </router-link>
            <router-link
              v-if="canUseInventoryClaims"
              class="sidebar__sublink"
              :class="{ 'is-current': route.name === 'my-inventory' }"
              to="/inventory/mine"
            >
              <span class="sidebar__link-text">我的库存管理</span>
            </router-link>
          </div>
        </div>
        <router-link
          v-if="canManageSettings"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'basic-settings' }"
          to="/settings/basic"
        >
          <span class="sidebar__link-icon">基</span>
          <span class="sidebar__link-text">产品管理</span>
        </router-link>
        <router-link
          v-if="canManageSettings"
          class="sidebar__link"
          :class="{ 'is-current': route.name === 'system-settings' }"
          to="/settings/system"
        >
          <span class="sidebar__link-icon">API</span>
          <span class="sidebar__link-text">系统设置</span>
        </router-link>
        <router-link class="sidebar__link" to="/notifications">
          <span class="sidebar__link-icon">信</span>
          <span class="sidebar__link-text">站内消息</span>
        </router-link>
        <router-link v-if="isAdmin" class="sidebar__link" to="/settings/users">
          <span class="sidebar__link-icon">账</span>
          <span class="sidebar__link-text">账号管理</span>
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

  <el-dialog
    v-model="popupVisible"
    title="系统消息确认"
    width="560px"
    :show-close="false"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
  >
    <div v-if="currentPopupNotification" class="popup-message">
      <div class="popup-message__head">
        <el-tag type="warning" effect="light">需确认</el-tag>
        <strong>{{ currentPopupNotification.notify_title }}</strong>
      </div>
      <p class="popup-message__meta">
        <span>{{ currentPopupNotification.sender_name || '系统' }}</span>
        <span>{{ formatDateTime(currentPopupNotification.created_at) }}</span>
      </p>
      <p class="popup-message__content">
        {{ currentPopupNotification.notify_content || '暂无内容' }}
      </p>
    </div>
    <template #footer>
      <el-button type="primary" :loading="popupSaving" @click="acknowledgePopupNotification">
        {{ popupActionLabel }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { ArrowDown, Bell } from "@element-plus/icons-vue";

import { emitNotificationChanged, getNotifications, getPopupNotifications, markNotificationRead, NOTIFICATION_CHANGED_EVENT } from '../api/notification';
import { changeCurrentUserPassword } from "../api/user";
import { clearAuth, hasAnyRole } from "../utils/auth";
import { formatDateTime } from "../utils/common";
import { useAuthStore } from "../stores/auth";
import { useNotificationStore } from "../stores/notification";

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const notificationStore = useNotificationStore();
const user = computed(() => authStore.user);
const canViewInventory = hasAnyRole(["admin", "purchaser", "user"]);
const canViewErpInventory = hasAnyRole(["admin", "purchaser", "user"]);
const canUseInventoryClaims = hasAnyRole(["user"]);
const showInventoryMenu = canViewInventory;
const canViewFactoryPreorders = hasAnyRole(["admin", "purchaser", "user"]);
const canManageSettings = hasAnyRole(["admin", "purchaser"]);
const isAdmin = hasAnyRole(["admin"]);
const isDashboardRoute = computed(() => route.name === "dashboard");
const passwordSaving = ref(false);
const unreadCount = computed(() => notificationStore.unreadCount);
const popupQueue = ref([]);
const popupVisible = ref(false);
const popupSaving = ref(false);
const currentPopupNotification = computed(() => popupQueue.value[0] || null);
const popupActionLabel = computed(() => (popupQueue.value.length > 1 ? '我已知晓，下一条' : '我已知晓'));
const sidebarCollapsed = ref(false);
const inventoryMenuOpen = ref(false);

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

function toggleInventoryMenu() {
  inventoryMenuOpen.value = !inventoryMenuOpen.value;
}

const pageHeading = computed(() => {
  if (route.name === "dashboard") {
    return "业务监控总览";
  }
  if (route.name === "inventory") {
    return "ERP库存管理";
  }
  if (route.name === "my-inventory") {
    return "我的库存管理";
  }
  if (route.name === "orders") {
    return "订单列表";
  }
  if (route.name === "factory-preorders") {
    return "工厂备货预付单";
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
    return "工作台 / 库存管理 / ERP库存管理";
  }
  if (route.name === "my-inventory") {
    return "工作台 / 库存管理 / 我的库存管理";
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
  if (route.name === "factory-preorders") {
    return "采购管理 / 工厂备货预付单";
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
  const name = user.value?.real_name || user.value?.username || "用户";
  return name.slice(0, 1).toUpperCase();
});

const userRoleLabel = computed(() => {
  if (user.value?.roles?.includes("admin")) {
    return "系统管理员";
  }
  if (user.value?.roles?.includes("purchaser")) {
    return "采购";
  }
  return "运营";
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

  if (!user.value?.id) {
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
      page_size: 1,
      count_only: true
    });
    notificationStore.setUnreadCount(Number(response.unread_total || 0));
  } catch {
    notificationStore.setUnreadCount(0);
  }
}

async function fetchPopupNotifications() {
  try {
    const response = await getPopupNotifications();
    popupQueue.value = response.items || [];
    popupVisible.value = popupQueue.value.length > 0;
  } catch {
    popupQueue.value = [];
    popupVisible.value = false;
  }
}

async function syncNotifications() {
  await Promise.all([fetchUnreadCount(), fetchPopupNotifications()]);
}

async function acknowledgePopupNotification() {
  const current = currentPopupNotification.value;
  if (!current || popupSaving.value) {
    return;
  }

  popupSaving.value = true;
  try {
    await markNotificationRead(current.id);
    popupQueue.value = popupQueue.value.filter((item) => item.id !== current.id);
    popupVisible.value = popupQueue.value.length > 0;
    emitNotificationChanged();
  } finally {
    popupSaving.value = false;
  }
}

onMounted(() => {
  sidebarCollapsed.value = window.localStorage.getItem("layout-sidebar-collapsed") === "1";
  inventoryMenuOpen.value = ["inventory", "my-inventory"].includes(route.name);
  syncNotifications();
  window.addEventListener(NOTIFICATION_CHANGED_EVENT, syncNotifications);
});

onBeforeUnmount(() => {
  window.removeEventListener(NOTIFICATION_CHANGED_EVENT, syncNotifications);
});

watch(
  () => route.fullPath,
  () => {
    if (["inventory", "my-inventory"].includes(route.name)) {
      inventoryMenuOpen.value = true;
    }
    syncNotifications();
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
  gap: 12px;
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  height: 56px;
  padding: 0 14px;
  border-radius: 14px;
  color: rgba(236, 244, 255, 0.9);
  text-decoration: none;
  transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
  box-sizing: border-box;
}

.sidebar__group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sidebar__group-title {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  width: 100%;
  height: 52px;
  padding: 0 12px;
  border: 1px solid transparent;
  color: rgba(236, 244, 255, 0.9);
  font-size: 15px;
  font-weight: 700;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.03);
  text-decoration: none;
  transition: background-color 0.2s ease, border-color 0.2s ease, color 0.2s ease;
  box-sizing: border-box;
  cursor: pointer;
}

.sidebar__group-title .sidebar__link-icon {
  width: 32px;
  height: 32px;
  flex: 0 0 32px;
  display: inline-grid;
  place-items: center;
  border-radius: 10px;
  background: rgba(83, 151, 255, 0.16);
  color: #d9e9ff;
  box-shadow: inset 0 0 0 1px rgba(133, 184, 255, 0.16);
}

.sidebar__group-arrow {
  margin-left: auto;
  width: 8px;
  height: 8px;
  border-right: 2px solid rgba(218, 232, 255, 0.7);
  border-bottom: 2px solid rgba(218, 232, 255, 0.7);
  transform: rotate(45deg);
  transition: transform 0.2s ease, border-color 0.2s ease;
}

.sidebar__group-title.is-open .sidebar__group-arrow {
  transform: rotate(225deg);
}

.sidebar__submenu {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 2px 0 0 16px;
  padding: 4px 0 4px 16px;
  border-left: 1px solid rgba(162, 190, 230, 0.22);
}

.sidebar__sublink {
  min-height: 34px;
  display: flex;
  align-items: center;
  min-width: 0;
  margin-left: 0;
  padding: 0 12px;
  border-radius: 10px;
  color: rgba(236, 244, 255, 0.72);
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
  transition: background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.sidebar__link-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar__link:hover,
.sidebar__group-title:hover {
  background: rgba(255, 255, 255, 0.07);
  border-color: rgba(157, 196, 255, 0.16);
  color: #ffffff;
}

.sidebar__group-title:hover .sidebar__group-arrow {
  border-color: rgba(255, 255, 255, 0.9);
}

.sidebar__sublink:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #ffffff;
}

.sidebar__link.router-link-active,
.sidebar__link.is-current,
.sidebar__sublink.router-link-active,
.sidebar__sublink.is-current {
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
