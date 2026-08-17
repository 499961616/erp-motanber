<template>
  <div class="page">
    <div class="page__glow page__glow--left"></div>
    <div class="page__glow page__glow--right"></div>

    <section class="login-card">
      <div class="login-card__visual">
        <div class="visual-copy">
          <span class="visual-copy__eyebrow">INTERNAL LOGISTICS</span>
          <h1>魔坦奇物流管理系统</h1>
          <span class="visual-copy__accent"></span>
          <p>先把登录和订单链路跑通，后面我们再接状态流转、ERP 同步、付款和留痕页面。</p>
        </div>

        <div class="visual-scene" aria-hidden="true">
          <div class="visual-scene__map"></div>
          <div class="visual-scene__route"></div>
          <div class="visual-scene__node visual-scene__node--a"></div>
          <div class="visual-scene__node visual-scene__node--b"></div>
          <div class="visual-scene__node visual-scene__node--c"></div>
          <div class="visual-scene__node visual-scene__node--d"></div>
          <div class="visual-scene__container visual-scene__container--mid"></div>
          <div class="visual-scene__container visual-scene__container--right"></div>
          <div class="visual-scene__pole"></div>
          <div class="visual-scene__pin">
            <span></span>
          </div>
          <div class="visual-scene__truck">
            <div class="truck__cargo"></div>
            <div class="truck__cab"></div>
            <div class="truck__wheel truck__wheel--1"></div>
            <div class="truck__wheel truck__wheel--2"></div>
            <div class="truck__wheel truck__wheel--3"></div>
          </div>
        </div>
      </div>

      <div class="login-card__form">
        <el-form :model="form" label-position="top" @submit.prevent="handleLogin">
          <el-form-item label="账号" class="form-item">
            <el-input v-model="form.username" placeholder="请输入账号" size="large" />
          </el-form-item>

          <el-form-item label="密码" class="form-item">
            <el-input v-model="form.password" show-password placeholder="请输入密码" size="large" />
          </el-form-item>

          <div class="remember-row">
            <el-checkbox v-model="form.remember">记住账号</el-checkbox>
          </div>

          <el-button type="primary" class="submit" :loading="loading" @click="handleLogin">
            登录系统
          </el-button>

          <div class="form-divider" aria-hidden="true">
            <span class="form-divider__line"></span>
            <span class="form-divider__badge">
              <svg viewBox="0 0 24 24" fill="none">
                <path
                  d="M12 3.5 18.5 6v5.4c0 4.1-2.55 7.8-6.5 9.1-3.95-1.3-6.5-5-6.5-9.1V6L12 3.5Z"
                  stroke="currentColor"
                  stroke-width="1.7"
                  stroke-linejoin="round"
                />
                <path
                  d="m9.5 11.9 1.7 1.7 3.5-3.7"
                  stroke="currentColor"
                  stroke-width="1.7"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
            </span>
            <span class="form-divider__line"></span>
          </div>
        </el-form>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { useRoute, useRouter } from "vue-router";

import { login } from "../api/auth";
import { setAuth } from "../utils/auth";

const router = useRouter();
const route = useRoute();
const loading = ref(false);
const REMEMBER_KEY = "logistics_remembered_login";

const form = reactive({
  username: "",
  password: "",
  remember: true
});

function loadRememberedLogin() {
  const remembered = localStorage.getItem(REMEMBER_KEY);
  if (!remembered) {
    form.remember = false;
    return;
  }

  try {
    const parsed = JSON.parse(remembered);
    form.username = parsed.username || "";
    form.password = "";
    form.remember = !!parsed.username;
  } catch {
    form.remember = false;
    localStorage.removeItem(REMEMBER_KEY);
  }
}

function persistRememberedLogin() {
  if (!form.remember) {
    localStorage.removeItem(REMEMBER_KEY);
    return;
  }

  localStorage.setItem(
    REMEMBER_KEY,
    JSON.stringify({
      username: form.username
    })
  );
}

async function handleLogin() {
  if (!form.username || !form.password) {
    ElMessage.warning("请输入账号和密码");
    return;
  }

  loading.value = true;
  try {
    const response = await login({
      username: form.username,
      password: form.password
    });
    setAuth(response.access_token, response.user);
    persistRememberedLogin();
    ElMessage.success("登录成功");
    router.push(route.query.redirect || "/dashboard");
  } catch (error) {
    if (error?.response?.status === 401) {
      ElMessage.error("账号或密码错误");
      return;
    }

    ElMessage.error(error?.response?.data?.detail || "登录失败，请稍后重试");
  } finally {
    loading.value = false;
  }
}

watch(
  () => form.remember,
  (remember) => {
    if (!remember) {
      localStorage.removeItem(REMEMBER_KEY);
    }
  }
);

onMounted(() => {
  loadRememberedLogin();
});
</script>

<style scoped>
.page {
  --gold: #c99a53;
  --navy: #122d54;
  --blue: #1f77f2;
  --panel-border: rgba(194, 214, 240, 0.7);
  min-height: 100vh;
  position: relative;
  overflow: hidden;
  display: grid;
  place-items: center;
  padding: 32px;
  background:
    radial-gradient(circle at 20% 18%, rgba(255, 255, 255, 0.96), rgba(255, 255, 255, 0.2) 26%, transparent 44%),
    radial-gradient(circle at 80% 14%, rgba(255, 255, 255, 0.88), rgba(255, 255, 255, 0.18) 22%, transparent 42%),
    linear-gradient(135deg, #dce8fb 0%, #edf4fd 25%, #f8fbff 50%, #ebf2fb 75%, #dfe9f7 100%);
}

.page::before,
.page::after {
  content: "";
  position: absolute;
  inset: auto;
  width: 120vw;
  height: 120vw;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.35);
  pointer-events: none;
}

.page::before {
  top: -78vw;
  left: -30vw;
}

.page::after {
  right: -52vw;
  bottom: -82vw;
}

.page__glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(10px);
  pointer-events: none;
}

.page__glow--left {
  top: 8%;
  left: 6%;
  width: 240px;
  height: 240px;
  background: radial-gradient(circle, rgba(255, 255, 255, 0.9), transparent 68%);
}

.page__glow--right {
  right: 8%;
  bottom: 12%;
  width: 320px;
  height: 320px;
  background: radial-gradient(circle, rgba(255, 255, 255, 0.75), transparent 70%);
}

.login-card {
  position: relative;
  z-index: 1;
  width: min(1360px, 100%);
  min-height: 760px;
  display: grid;
  grid-template-columns: 1.03fr 0.97fr;
  border-radius: 36px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.78);
  background: rgba(255, 255, 255, 0.78);
  box-shadow:
    0 30px 80px rgba(83, 114, 156, 0.22),
    inset 0 1px 0 rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(16px);
}

.login-card__visual {
  position: relative;
  padding: 88px 78px 0;
  background:
    radial-gradient(circle at 20% 12%, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.28) 32%, transparent 60%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.9), rgba(242, 247, 253, 0.78));
}

.login-card__visual::before {
  content: "";
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 80% 18%, rgba(208, 225, 250, 0.5), transparent 35%),
    radial-gradient(circle at 35% 100%, rgba(155, 192, 238, 0.24), transparent 38%);
  pointer-events: none;
}

.login-card__visual::after {
  content: "";
  position: absolute;
  top: 0;
  right: 0;
  width: 1px;
  height: 100%;
  background: linear-gradient(180deg, rgba(221, 231, 246, 0.95), rgba(209, 223, 241, 0.5));
}

.visual-copy {
  position: relative;
  z-index: 2;
  max-width: 540px;
}

.visual-copy__eyebrow {
  display: inline-block;
  margin-bottom: 28px;
  color: var(--gold);
  font-size: 22px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.visual-copy h1 {
  margin: 0;
  color: var(--navy);
  font-size: clamp(38px, 3.25vw, 60px);
  line-height: 1.08;
  font-weight: 800;
  white-space: nowrap;
  letter-spacing: 0.03em;
}

.visual-copy__accent {
  display: block;
  width: 76px;
  height: 7px;
  margin: 34px 0 30px;
  border-radius: 999px;
  background: linear-gradient(90deg, #c89547, #d9b06d);
  box-shadow: 0 6px 14px rgba(201, 154, 83, 0.22);
}

.visual-copy p {
  margin: 0;
  max-width: 560px;
  color: #6d7f98;
  font-size: 20px;
  line-height: 1.9;
}

.visual-scene {
  position: absolute;
  inset: auto 0 0 0;
  height: 58%;
  overflow: hidden;
}

.visual-scene__map {
  position: absolute;
  top: 6%;
  left: 20%;
  width: 76%;
  height: 58%;
  opacity: 0.55;
  background:
    radial-gradient(circle, rgba(129, 176, 236, 0.42) 0 2px, transparent 2.6px) 0 0 / 16px 16px;
  clip-path: polygon(16% 14%, 35% 4%, 56% 8%, 76% 0, 92% 16%, 90% 35%, 98% 46%, 78% 58%, 71% 76%, 46% 84%, 28% 72%, 15% 56%, 0 34%);
  filter: blur(0.2px);
}

.visual-scene__route {
  position: absolute;
  right: -4%;
  bottom: 14%;
  width: 48%;
  height: 46%;
  border: 4px dashed rgba(112, 168, 238, 0.82);
  border-color: rgba(112, 168, 238, 0.82) transparent transparent transparent;
  border-radius: 50%;
  transform: rotate(-8deg);
}

.visual-scene__route::before,
.visual-scene__route::after {
  content: "";
  position: absolute;
  border-radius: 999px;
}

.visual-scene__route::before {
  left: -46%;
  bottom: -8%;
  width: 60%;
  height: 58%;
  border: 4px dashed rgba(112, 168, 238, 0.7);
  border-color: rgba(112, 168, 238, 0.7) transparent transparent transparent;
  border-radius: 50%;
  transform: rotate(14deg);
}

.visual-scene__route::after {
  right: 16%;
  top: 12%;
  width: 20px;
  height: 20px;
  background: rgba(108, 167, 241, 0.92);
  box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.72);
}

.visual-scene__node {
  position: absolute;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: rgba(125, 176, 241, 0.94);
  box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.6);
}

.visual-scene__node--a {
  right: 23%;
  top: 35%;
}

.visual-scene__node--b {
  right: 1%;
  top: 55%;
}

.visual-scene__node--c {
  right: 29%;
  bottom: 20%;
}

.visual-scene__node--d {
  left: 72%;
  bottom: 11%;
  width: 14px;
  height: 14px;
}

.visual-scene__container,
.visual-scene__pole,
.visual-scene__truck,
.visual-scene__pin {
  position: absolute;
}

.visual-scene__container {
  border-radius: 10px;
  border: 2px solid rgba(137, 180, 235, 0.72);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.86), rgba(225, 237, 252, 0.82)),
    repeating-linear-gradient(
      90deg,
      rgba(119, 163, 229, 0.32) 0 1px,
      transparent 1px 26px
    );
  box-shadow: inset 0 -18px 28px rgba(114, 157, 218, 0.12);
}

.visual-scene__container::before {
  content: "";
  position: absolute;
  inset: 10px 10px auto;
  height: 10px;
  border-radius: 999px;
  background: repeating-linear-gradient(
    90deg,
    rgba(119, 163, 229, 0.42) 0 2px,
    transparent 2px 10px
  );
}

.visual-scene__container--mid {
  right: 20%;
  bottom: 28%;
  width: 188px;
  height: 128px;
  transform: perspective(600px) rotateY(-16deg);
}

.visual-scene__container--right {
  right: -2%;
  bottom: 10%;
  width: 214px;
  height: 148px;
  transform: perspective(600px) rotateY(-18deg);
}

.visual-scene__pole {
  right: 24%;
  bottom: 9%;
  width: 18px;
  height: 86px;
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(194, 219, 247, 0.95), rgba(136, 176, 227, 0.96));
  box-shadow: 0 10px 18px rgba(103, 146, 205, 0.16);
}

.visual-scene__pin {
  left: 49%;
  bottom: 16%;
  width: 116px;
  height: 154px;
  transform: translateX(-50%);
  filter: drop-shadow(0 20px 18px rgba(205, 164, 88, 0.25));
}

.visual-scene__pin::before {
  content: "";
  position: absolute;
  left: 50%;
  bottom: 0;
  width: 76px;
  height: 24px;
  border-radius: 50%;
  background: rgba(168, 196, 232, 0.32);
  transform: translateX(-50%);
}

.visual-scene__pin span {
  position: absolute;
  left: 50%;
  top: 0;
  width: 82px;
  height: 118px;
  transform: translateX(-50%);
  background: linear-gradient(180deg, #f7cf82, #e8af49 65%, #c98f32 100%);
  clip-path: path("M41 0C18.4 0 0 18.4 0 41c0 31.3 41 77 41 77s41-45.7 41-77C82 18.4 63.6 0 41 0Zm0 58.8c-9.8 0-17.8-8-17.8-17.8S31.2 23.2 41 23.2 58.8 31.2 58.8 41 50.8 58.8 41 58.8Z");
}

.visual-scene__truck {
  left: 4%;
  bottom: 5%;
  width: 340px;
  height: 168px;
}

.truck__cargo,
.truck__cab {
  position: absolute;
  bottom: 28px;
  background: linear-gradient(180deg, #fefefe, #deebfb 92%);
  border: 2px solid rgba(128, 171, 228, 0.46);
  box-shadow:
    inset 0 -14px 24px rgba(116, 160, 221, 0.18),
    0 24px 34px rgba(88, 123, 177, 0.12);
}

.truck__cargo {
  left: 0;
  width: 236px;
  height: 106px;
  border-radius: 12px 8px 10px 10px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.95), rgba(222, 235, 251, 0.95)),
    repeating-linear-gradient(
      90deg,
      rgba(128, 171, 228, 0.28) 0 1px,
      transparent 1px 18px
    );
}

.truck__cargo::before {
  content: "";
  position: absolute;
  top: -10px;
  left: 10px;
  right: 8px;
  height: 18px;
  border-radius: 10px 10px 6px 6px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 1), rgba(234, 242, 251, 0.9));
  transform: skewX(12deg);
}

.truck__cab {
  left: 214px;
  width: 102px;
  height: 82px;
  border-radius: 24px 18px 12px 12px;
}

.truck__cab::before {
  content: "";
  position: absolute;
  top: 14px;
  left: 14px;
  width: 54px;
  height: 32px;
  border-radius: 12px 12px 8px 8px;
  background: linear-gradient(180deg, rgba(94, 120, 156, 0.9), rgba(39, 65, 101, 1));
}

.truck__cab::after {
  content: "";
  position: absolute;
  bottom: 14px;
  left: 18px;
  width: 56px;
  height: 10px;
  border-radius: 999px;
  background: rgba(35, 61, 97, 0.92);
}

.truck__wheel {
  position: absolute;
  bottom: 0;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background:
    radial-gradient(circle, #7d92ad 0 8px, #f7fbff 8px 12px, #1f3149 12px 100%);
  box-shadow: 0 10px 16px rgba(64, 85, 116, 0.16);
}

.truck__wheel--1 {
  left: 34px;
}

.truck__wheel--2 {
  left: 106px;
}

.truck__wheel--3 {
  left: 244px;
}

.login-card__form {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 72px 64px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.88), rgba(251, 253, 255, 0.82));
}

.login-card__form :deep(.el-form) {
  width: min(560px, 100%);
}

.form-item {
  margin-bottom: 34px;
}

.login-card__form :deep(.el-form-item__label) {
  margin-bottom: 12px;
  color: #1c2f4f;
  font-size: 20px;
  font-weight: 700;
}

.login-card__form :deep(.el-input__wrapper) {
  min-height: 66px;
  border-radius: 16px;
  box-shadow: inset 0 0 0 1px var(--panel-border);
  background: rgba(255, 255, 255, 0.9);
}

.login-card__form :deep(.el-input__wrapper.is-focus) {
  box-shadow:
    inset 0 0 0 1px rgba(57, 133, 247, 0.95),
    0 0 0 4px rgba(31, 119, 242, 0.08);
}

.login-card__form :deep(.el-input__inner) {
  color: #22334f;
  font-size: 18px;
}

.submit {
  width: 100%;
  height: 66px;
  margin-top: 12px;
  border: none;
  border-radius: 16px;
  background: linear-gradient(90deg, #2681f4, #0d63eb);
  box-shadow: 0 16px 28px rgba(34, 118, 236, 0.22);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.remember-row {
  display: flex;
  align-items: center;
  margin: -8px 0 8px;
}

.login-card__form :deep(.el-checkbox) {
  color: #6d7f98;
  font-size: 15px;
  font-weight: 500;
}

.login-card__form :deep(.el-checkbox__input.is-checked .el-checkbox__inner) {
  background-color: #1f77f2;
  border-color: #1f77f2;
}

.login-card__form :deep(.el-checkbox__input.is-checked + .el-checkbox__label) {
  color: #315682;
}

.submit:hover,
.submit:focus-visible {
  background: linear-gradient(90deg, #1f77f2, #0b59d7);
}

.form-divider {
  display: flex;
  align-items: center;
  gap: 18px;
  margin-top: 42px;
}

.form-divider__line {
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, rgba(214, 226, 243, 0.1), rgba(205, 219, 239, 0.95), rgba(214, 226, 243, 0.1));
}

.form-divider__badge {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  color: #8db7ef;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(236, 244, 254, 0.94));
  box-shadow:
    inset 0 0 0 1px rgba(206, 222, 243, 0.92),
    0 10px 20px rgba(114, 156, 213, 0.12);
}

.form-divider__badge svg {
  width: 24px;
  height: 24px;
}

@media (max-width: 1280px) {
  .login-card {
    min-height: 700px;
  }

  .login-card__visual {
    padding: 72px 48px 0;
  }

  .visual-copy h1 {
    font-size: 48px;
  }

  .visual-copy p {
    font-size: 18px;
  }

  .login-card__form {
    padding: 56px 40px;
  }
}

@media (max-width: 1024px) {
  .page {
    padding: 20px;
  }

  .login-card {
    grid-template-columns: 1fr;
    min-height: auto;
  }

  .login-card__visual {
    min-height: 480px;
    padding: 56px 32px 0;
  }

  .login-card__visual::after {
    top: auto;
    bottom: 0;
    width: 100%;
    height: 1px;
  }

  .login-card__form {
    padding: 40px 28px 48px;
  }

  .visual-copy__eyebrow {
    font-size: 18px;
  }

  .visual-copy h1 {
    font-size: 40px;
    white-space: normal;
  }

  .visual-copy__accent {
    margin: 24px 0 20px;
  }

  .visual-scene__truck {
    transform: scale(0.84);
    transform-origin: left bottom;
  }

  .visual-scene__pin {
    left: 56%;
    bottom: 12%;
    transform: translateX(-50%) scale(0.82);
  }
}

@media (max-width: 640px) {
  .page {
    padding: 14px;
  }

  .login-card {
    border-radius: 24px;
  }

  .login-card__visual {
    min-height: 420px;
    padding: 40px 22px 0;
  }

  .visual-copy__eyebrow {
    margin-bottom: 18px;
    font-size: 15px;
  }

  .visual-copy h1 {
    font-size: 34px;
    white-space: normal;
  }

  .visual-copy p {
    font-size: 16px;
    line-height: 1.7;
  }

  .login-card__form {
    padding: 28px 18px 34px;
  }

  .login-card__form :deep(.el-form-item__label) {
    font-size: 17px;
  }

  .login-card__form :deep(.el-input__wrapper) {
    min-height: 58px;
  }

  .submit {
    height: 58px;
    border-radius: 14px;
  }

  .visual-scene {
    height: 50%;
  }

  .visual-scene__map {
    top: 10%;
    left: 28%;
    width: 62%;
  }

  .visual-scene__truck {
    left: -2%;
    bottom: 3%;
    transform: scale(0.6);
  }

  .visual-scene__pin {
    left: 56%;
    bottom: 8%;
    transform: translateX(-50%) scale(0.66);
  }

  .visual-scene__container--mid {
    right: 18%;
    bottom: 22%;
    transform: scale(0.74) perspective(600px) rotateY(-16deg);
  }

  .visual-scene__container--right {
    right: -8%;
    bottom: 8%;
    transform: scale(0.74) perspective(600px) rotateY(-18deg);
  }

  .visual-scene__pole,
  .visual-scene__route,
  .visual-scene__node--a,
  .visual-scene__node--b {
    display: none;
  }
}
</style>
