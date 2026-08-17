<template>
  <MainLayout>
    <div class="panel-head">
      <div>
        <h2>账号管理</h2>
        <p>管理员可创建用户、采购和管理员账号，并管理角色与启停状态。</p>
      </div>
      <el-button type="primary" @click="openDialog()">新增账号</el-button>
    </div>

    <div class="search-bar">
      <el-input v-model="keyword" clearable placeholder="搜索账号、姓名、邮箱、手机号、角色" />
    </div>

    <el-card shadow="never" class="table-card">
      <el-table :data="filteredUsers" v-loading="loading" stripe>
        <el-table-column prop="username" label="登录账号" min-width="140" />
        <el-table-column prop="real_name" label="姓名" min-width="120" />
        <el-table-column label="角色" width="120">
          <template #default="{ row }">
            {{ formatRole(row.roles?.[0]) }}
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column prop="phone" label="手机号" min-width="140" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'info'">
              {{ row.status === 1 ? "启用" : "停用" }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="primary" @click="openPermissionDialog(row)">权限</el-button>
            <el-button link @click="openPasswordDialog(row)">重置密码</el-button>
            <el-button
              link
              type="danger"
              :disabled="row.id === currentUser?.id"
              @click="handleDeleteUser(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialog.visible" :title="dialog.isEdit ? '编辑账号' : '新增账号'" width="560px">
      <el-form :model="dialog.form" label-width="100px">
        <el-form-item label="登录账号">
          <el-input v-model.trim="dialog.form.username" :disabled="dialog.isEdit" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model.trim="dialog.form.real_name" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="dialog.form.role_code" class="full-width" :disabled="dialog.isSelf">
            <el-option label="用户" value="user" />
            <el-option label="采购" value="purchaser" />
            <el-option label="管理员" value="admin" />
          </el-select>
          <div v-if="dialog.isSelf" class="field-tip">当前登录管理员不能修改自己的角色。</div>
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model.trim="dialog.form.email" />
        </el-form-item>
        <el-form-item label="手机号">
          <el-input v-model.trim="dialog.form.phone" />
        </el-form-item>
        <el-form-item v-if="!dialog.isEdit" label="登录密码">
          <el-input
            v-model.trim="dialog.form.password"
            type="password"
            show-password
            placeholder="默认已填，可直接使用或修改"
          />
          <div class="field-tip">默认初始密码为 `Admin@123456`，创建后可在列表中单独重置。</div>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="dialog.form.status" class="full-width" :disabled="dialog.isSelf">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
          <div v-if="dialog.isSelf" class="field-tip">当前登录管理员不能停用自己的账号。</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="passwordDialog.visible" title="重置密码" width="460px">
      <el-form :model="passwordDialog" label-width="100px">
        <el-form-item label="登录账号">
          <el-input v-model="passwordDialog.username" disabled />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input
            v-model.trim="passwordDialog.password"
            type="password"
            show-password
            placeholder="请输入新密码"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="passwordSaving" @click="submitPasswordDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="permissionDialog.visible" title="数据权限" width="720px">
      <div class="permission-head">
        <el-input v-model="permissionDialog.username" disabled />
        <el-button :loading="permissionDialog.loading" @click="fetchPermissionTree">刷新</el-button>
      </div>
      <el-alert
        v-if="permissionDialog.isAdmin"
        type="info"
        show-icon
        :closable="false"
        title="管理员默认拥有全部数据权限，下面配置仅作为备用记录。"
      />
      <el-tree
        ref="permissionTreeRef"
        class="permission-tree"
        node-key="id"
        show-checkbox
        :data="permissionDialog.tree"
        :props="{ label: 'label', children: 'children' }"
        default-expand-all
      />
      <template #footer>
        <el-button @click="permissionDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="permissionDialog.saving" @click="submitPermissionDialog">保存</el-button>
      </template>
    </el-dialog>
  </MainLayout>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { formatDateTime } from "../utils/common";

import {
  createUser,
  deleteUser,
  getUserDataPermissions,
  getUserDataPermissionTree,
  getUserList,
  resetUserPassword,
  updateUser,
  updateUserDataPermissions
} from "../api/user";
import MainLayout from "../layouts/MainLayout.vue";
import { getCurrentUser } from "../utils/auth";

const currentUser = getCurrentUser();
const loading = ref(false);
const saving = ref(false);
const passwordSaving = ref(false);
const keyword = ref("");
const users = ref([]);

const dialog = reactive({
  visible: false,
  isEdit: false,
  isSelf: false,
  userId: null,
  form: createDefaultForm()
});

const passwordDialog = reactive({
  visible: false,
  userId: null,
  username: "",
  password: ""
});

const permissionTreeRef = ref(null);
const permissionDialog = reactive({
  visible: false,
  loading: false,
  saving: false,
  userId: null,
  username: "",
  isAdmin: false,
  tree: [],
  checkedKeys: []
});

const filteredUsers = computed(() => {
  const text = keyword.value.trim().toLowerCase();
  if (!text) {
    return users.value;
  }
  return users.value.filter((item) => {
    const haystack = [
      item.username,
      item.real_name,
      item.email || "",
      item.phone || "",
      ...(item.roles || [])
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(text);
  });
});

function createDefaultForm() {
  return {
    username: "",
    real_name: "",
    role_code: "user",
    email: "",
    phone: "",
    password: "Admin@123456",
    status: 1
  };
}

function formatRole(roleCode) {
  const roleMap = {
    user: "用户",
    purchaser: "采购",
    admin: "管理员"
  };
  return roleMap[roleCode] || roleCode || "-";
}

async function fetchUsers() {
  loading.value = true;
  try {
    const response = await getUserList();
    users.value = response.items || [];
  } finally {
    loading.value = false;
  }
}

function openDialog(row = null) {
  dialog.visible = true;
  dialog.isEdit = Boolean(row);
  dialog.isSelf = Boolean(row && row.id === currentUser?.id);
  dialog.userId = row?.id || null;
  dialog.form = row
    ? {
        username: row.username,
        real_name: row.real_name,
        role_code: row.roles?.[0] || "user",
        email: row.email || "",
        phone: row.phone || "",
        status: row.status
      }
    : createDefaultForm();
}

async function submitDialog() {
  if (!dialog.form.username || !dialog.form.real_name || !dialog.form.role_code) {
    ElMessage.warning("请补全账号、姓名和角色");
    return;
  }
  if (!dialog.isEdit && !dialog.form.password) {
    ElMessage.warning("请输入初始密码");
    return;
  }

  saving.value = true;
  try {
    if (dialog.isEdit && dialog.userId) {
      const payload = {
        real_name: dialog.form.real_name,
        role_code: dialog.form.role_code,
        email: dialog.form.email || null,
        phone: dialog.form.phone || null,
        status: dialog.form.status
      };
      await updateUser(dialog.userId, payload);
      ElMessage.success("账号已更新");
    } else {
      await createUser({
        username: dialog.form.username,
        real_name: dialog.form.real_name,
        role_code: dialog.form.role_code,
        email: dialog.form.email || null,
        phone: dialog.form.phone || null,
        password: dialog.form.password,
        status: dialog.form.status
      });
      ElMessage.success("账号已创建");
    }
    dialog.visible = false;
    await fetchUsers();
  } finally {
    saving.value = false;
  }
}

function openPasswordDialog(row) {
  passwordDialog.visible = true;
  passwordDialog.userId = row.id;
  passwordDialog.username = row.username;
  passwordDialog.password = "Admin@123456";
}

async function submitPasswordDialog() {
  if (!passwordDialog.password) {
    ElMessage.warning("请输入新密码");
    return;
  }

  passwordSaving.value = true;
  try {
    await resetUserPassword(passwordDialog.userId, {
      password: passwordDialog.password
    });
    ElMessage.success("密码已重置");
    passwordDialog.visible = false;
    await fetchUsers();
  } finally {
    passwordSaving.value = false;
  }
}

function flattenPermissionTree(nodes = []) {
  return nodes.flatMap((node) => [node, ...flattenPermissionTree(node.children || [])]);
}

function normalizePermissionValue(value) {
  return (value || "").trim();
}

function samePermissionScope(left = {}, right = {}) {
  return [
    "country",
    "erp_warehouse_region",
    "erp_warehouse_address",
    "product_code",
    "color"
  ].every((field) => normalizePermissionValue(left[field]) === normalizePermissionValue(right[field]));
}

async function fetchPermissionTree() {
  permissionDialog.loading = true;
  try {
    const tree = await getUserDataPermissionTree();
    permissionDialog.tree = tree || [];
  } finally {
    permissionDialog.loading = false;
  }
}

async function openPermissionDialog(row) {
  permissionDialog.visible = true;
  permissionDialog.userId = row.id;
  permissionDialog.username = row.username;
  permissionDialog.isAdmin = (row.roles || []).includes("admin");
  permissionDialog.checkedKeys = [];
  await fetchPermissionTree();
  const response = await getUserDataPermissions(row.id);
  const nodes = flattenPermissionTree(permissionDialog.tree);
  permissionDialog.checkedKeys = (response.items || [])
    .map((item) => nodes.find((node) => samePermissionScope(node.permission, item))?.id)
    .filter(Boolean);
  await nextTick();
  permissionTreeRef.value?.setCheckedKeys(permissionDialog.checkedKeys);
}

async function submitPermissionDialog() {
  const checkedNodes = permissionTreeRef.value?.getCheckedNodes(false, false) || [];
  permissionDialog.saving = true;
  try {
    await updateUserDataPermissions(permissionDialog.userId, {
      items: checkedNodes.map((node) => node.permission).filter(Boolean)
    });
    ElMessage.success("数据权限已保存");
    permissionDialog.visible = false;
  } finally {
    permissionDialog.saving = false;
  }
}

async function handleDeleteUser(row) {
  if (row.id === currentUser?.id) {
    ElMessage.warning("不能删除当前登录账号");
    return;
  }

  try {
    await ElMessageBox.confirm(
      `确定删除账号「${row.username}」吗？删除后该账号将无法登录；已有订单记录的账号不能删除，请改为停用。`,
      "删除账号",
      {
        type: "warning",
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger"
      }
    );
  } catch {
    return;
  }

  await deleteUser(row.id);
  ElMessage.success("账号已删除");
  await fetchUsers();
}

onMounted(fetchUsers);
</script>

<style scoped>
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.panel-head h2 {
  margin: 0 0 6px;
  font-size: 22px;
  color: #263746;
}

.panel-head p {
  margin: 0;
  color: #6c7885;
}

.search-bar {
  margin-bottom: 18px;
}

.table-card {
  border-radius: 20px;
  border: 1px solid #e7dccd;
  background: rgba(255, 255, 255, 0.92);
}

.full-width {
  width: 100%;
}

.field-tip {
  margin-top: 6px;
  color: #6c7885;
  font-size: 12px;
  line-height: 1.5;
}

.permission-head {
  display: flex;
  gap: 12px;
  margin-bottom: 12px;
}

.permission-tree {
  max-height: 520px;
  overflow: auto;
  margin-top: 12px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 10px;
}
</style>
