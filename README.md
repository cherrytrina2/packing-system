# 智能物流装箱系统 MVP

企业级可运行 MVP：Excel 导入、3D 自动装箱、人工拖拽调整、实时统计、方案管理、Excel/PDF 导出。

## 项目结构

```bash
frontend/   Next.js 15 + React 19 + Three.js 工作台
backend/    FastAPI + SQLAlchemy + OR-Tools 装箱服务
docker/     PostgreSQL、Redis、前后端一键启动
docs/       架构说明
```

## 本地开发

```bash
npm install
npm run dev
```

默认启动：

- 前端：[http://localhost:3000](http://localhost:3000)
- 后端 API：[http://localhost:8000/docs](http://localhost:8000/docs)

本地 `npm run dev` 会自动安装 `backend/requirements.txt` 并启动 FastAPI。未配置 `DATABASE_URL` 时后端使用本地 SQLite，Docker 环境使用 PostgreSQL。

## Docker

```bash
cd docker
docker compose up --build
```

## 主要 API

- `POST /api/upload`：上传 Excel 并返回货物预览与错误。
- `GET /api/upload/template`：下载 Excel 模板。
- `POST /api/packing/generate`：生成 3D 装箱方案。
- `GET /api/packing/{id}`：获取方案详情。
- `PATCH /api/packing/{id}/update`：人工调整箱体坐标并后端校验。
- `GET /api/packing/{id}/export?format=excel|pdf`：导出清单。

## 示例数据

前端新建装箱页内置示例货物，也可查看 `frontend/public/samples/cargo-sample.csv`。生产 Excel 模板请从页面或 `/api/upload/template` 下载。

## MVP 范围

已实现装柜业务闭环：导入、自动装箱、3D 可视化、人工调整、冲突校验、统计、导出、历史方案。遗传算法、模拟退火、多柜拆分、权限体系、WMS/TMS 对接作为后续企业化阶段预留。
