# SmartEdu XR Production Deployment

## 当前已验证

- Windows WPF Release 构建通过，客户端可复用 `/api/v1/`。
- `uvicorn` 可运行 Django ASGI HTTP、静态文件和单进程 WebSocket。
- 临时生产环境变量下 `manage.py check --deploy` 无问题。
- 本机 40 请求、8 并发健康接口冒烟：40/40 成功，P50 0.0661 秒。

以上是开发机验证，不等于生产容量、HTTPS、多 worker 或数据库故障转移验收。

## Docker Compose 模板

`docker-compose.production.yml` 提供 PostgreSQL 16、Redis 7、Django/Uvicorn 和
Nginx 模板。首次部署：

```powershell
Copy-Item deploy\.env.production.example deploy\.env.production
# 编辑 deploy\.env.production，填入随机密钥、数据库密码、域名和证书路径
docker compose --env-file deploy\.env.production -f deploy\docker-compose.production.yml up -d --build
docker compose -f deploy\docker-compose.production.yml exec web `
  python manage.py migrate --noinput
```

Windows 和 Linux 都可使用 Docker Compose，但本机目前没有验证 Docker 部署。
正式环境应先备份当前 SQLite，再建立独立 PostgreSQL 测试库，执行迁移、账号保全、
备份恢复、考试提交并发、资源下载并发和多客户端 WebSocket 测试。

## 生产必需值

- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `DJANGO_CSRF_TRUSTED_ORIGINS`
- `SMARTEDU_DB_NAME` / `SMARTEDU_DB_USER` / `SMARTEDU_DB_PASSWORD`
- `SMARTEDU_REDIS_URL`（共享缓存）
- HTTPS 证书和反向代理
- 真实备份目录、对象存储或持久媒体卷

不得把 `.env.production`、私钥、令牌或真实数据库提交到 Git。

## WebSocket 边界

同进程即时广播使用内存。设置正值 `SMARTEDU_ROOM_RECONCILE_SECONDS` 后，工作进程通过共享数据库同步消息、位置、朝向和 WebRTC 信令。两个 Uvicorn 进程已在共享 SQLite 的情况下实测双向音频。Nginx 模板配置了 WebSocket Upgrade。生产仍需验证 PostgreSQL、Redis 缓存、HTTPS、TURN、断线重连及容量。
