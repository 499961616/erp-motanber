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
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link @click="openPasswordDialog(row)">重置密码</el-button>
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
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";

import { createUser, getUserList, resetUserPassword, updateUser } from "../api/user";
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

function formatDateTime(value) {
  if (!value) {
    return "-";
  }
  return String(value).replace("T", " ").slice(0, 19);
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
</style>
