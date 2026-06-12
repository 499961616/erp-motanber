# 物流管理系统

当前仓库已包含一套最小可运行骨架：

- `frontend/`: Vue 3 + Element Plus
- `backend/`: FastAPI
- `sql/`: MySQL 初始化与种子数据
- `docker-compose.yml`: 本地 Docker 启动入口

## 启动方式

```bash
docker compose up --build
```

## 默认访问地址

- 前端: `http://localhost:5173`
- 后端: `http://localhost:8000`
- 后端健康检查: `http://localhost:8000/health`
- MySQL: `localhost:3307`

## 数据库初始化

容器首次启动时会自动执行：

- `sql/init.sql`
- `sql/seed.sql`

## 默认管理员

- 账号: `admin`
- 默认密码: `Admin@123456`

当前 `seed.sql` 中已经写入可用的 bcrypt 哈希，登录接口接通后可直接使用上述账号密码。正式上线前建议第一时间改密。

## 端口说明

为避免和本机已有容器冲突，当前默认端口为：

- MySQL: `3307`
- Backend: `8000`
- Frontend: `5173`

如需调整，可复制 `.env.example` 为 `.env` 后修改对应端口。
