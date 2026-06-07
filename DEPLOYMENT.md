# 免费部署说明

推荐组合：

- 后端：Render Free Web Service + Render Free Postgres
- 前端：Vercel Hobby

注意：Render 免费 Postgres 目前会在 30 天后过期，免费 Web Service 也可能空闲休眠。适合演示和试用，不适合正式生产。

## 1. 准备代码仓库

把当前项目推到 GitHub。Render 和 Vercel 都需要从 GitHub 仓库拉代码部署。

## 2. 部署后端到 Render

1. 打开 Render Dashboard。
2. 选择 New > Blueprint。
3. 选择这个 GitHub 仓库。
4. Render 会读取根目录的 `render.yaml`，创建：
   - `packing-backend`
   - `packing-db`
5. 部署完成后，打开后端域名，确认：

```text
https://你的后端域名.onrender.com/api/health
```

返回 `{"status":"ok"}` 就说明后端好了。

## 3. 部署前端到 Vercel

1. 打开 Vercel Dashboard。
2. New Project，选择这个 GitHub 仓库。
3. Root Directory 选择：

```text
frontend
```

4. Framework Preset 选择 Next.js。
5. 添加环境变量：

```text
NEXT_PUBLIC_API_BASE=https://你的后端域名.onrender.com/api
```

6. Deploy。

## 4. 更新后端 CORS

如果你用了自定义域名，或者不是 `*.vercel.app` 域名，在 Render 的 `packing-backend` 环境变量里把 `CORS_ORIGINS` 改成：

```json
["https://你的前端域名","http://localhost:3000","http://127.0.0.1:3000"]
```

然后 Redeploy 后端。

## 5. 本项目部署相关文件

- `render.yaml`：Render 后端和 Postgres 蓝图。
- `backend/Dockerfile`：后端镜像构建。
- `frontend`：Vercel 项目根目录。
