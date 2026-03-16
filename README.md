# BidMaster AI - 投标文件辅助编写工具

基于AI技术的投标文件辅助编写系统，帮助企业高效完成投标文件的编写工作。

## 项目简介

BidMaster AI 是一款企业级RAG应用，专为投标文件编写场景设计。系统支持：

- 招标文件智能解析（PDF/Word/Excel/PPT/OCR）
- 基于RAG技术的智能问答
- 投标内容智能生成
- 知识库管理
- 模板库管理

## 技术栈

### 前端
- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- React Query
- Shadcn/ui

### 后端
- FastAPI
- SQLAlchemy + Alembic
- PostgreSQL
- ChromaDB (向量数据库)
- Celery (异步任务)

### AI能力
- OpenAI API (支持配置为 DeepSeek/Kimi)
- RAG 检索增强生成

## 项目结构

```
BidMaster-AI/
├── apps/
│   ├── web/               # Next.js 前端应用
│   │   ├── src/
│   │   │   ├── app/       # App Router 页面
│   │   │   ├── components/ # UI组件
│   │   │   └── lib/      # 工具函数
│   │   └── package.json
│   │
│   └── api/               # FastAPI 后端应用
│       ├── app/
│       │   ├── core/     # 核心配置
│       │   ├── database/ # 数据库配置
│       │   ├── models/   # SQLAlchemy 模型
│       │   ├── schemas/  # Pydantic Schema
│       │   ├── routers/  # API 路由
│       │   └── services/ # 业务服务
│       ├── alembic/      # 数据库迁移
│       └── package.json
│
├── packages/
│   ├── shared/           # 共享类型定义
│   │   └── src/
│   │
│   └── rag-core/         # RAG 核心引擎
│       └── src/
│
├── package.json          # 根 workspace 配置
├── turbo.json           # Turborepo 配置
├── tsconfig.json        # TypeScript 配置
└── .env.example         # 环境变量模板
```

## 快速开始

### 前置要求

- Node.js 18+
- Python 3.10+
- PostgreSQL 14+
- Redis 7+

### 安装步骤

1. **克隆项目**

```bash
git clone <repository-url>
cd BidMaster-AI
```

2. **配置环境变量**

```bash
cp .env.example .env
# 编辑 .env 文件，填写实际配置
```

3. **安装前端依赖**

```bash
npm install
```

4. **安装后端依赖**

```bash
cd apps/api
pip install -r requirements.txt
```

5. **初始化数据库**

```bash
# 创建数据库
createdb bidmaster

# 运行迁移
cd apps/api
alembic upgrade head

# 初始化数据
python -m app.database.init_db
```

6. **启动服务**

```bash
# 启动后端 (终端1)
cd apps/api
uvicorn app.main:app --reload

# 启动前端 (终端2)
cd apps/web
npm run dev
```

7. **访问应用**

- 前端: http://localhost:3000
- 后端API: http://localhost:8000
- API文档: http://localhost:8000/docs

## 默认账号

- 邮箱: admin@bidmaster.ai
- 密码: admin123

## 功能模块

### 招标项目管理
- 创建、编辑、删除招标项目
- 上传招标文件（支持PDF/Word/Excel/PPT）
- 自动解析文档内容
- 管理投标章节

### 智能问答
- 基于RAG技术的对话系统
- 自动检索相关知识
- 生成专业回答
- 引用溯源

### 知识库管理
- 上传文档创建知识条目
- 自动向量化存储
- 智能搜索
- 知识分类管理

### 模板库
- 创建投标文件模板
- 章节结构定义
- 变量管理
- 模板复用

## API 接口

### 认证
- `POST /api/v1/auth/register` - 用户注册
- `POST /api/v1/auth/login` - 用户登录
- `GET /api/v1/auth/me` - 获取当前用户

### 招标项目
- `GET /api/v1/tenders` - 获取项目列表
- `POST /api/v1/tenders` - 创建项目
- `GET /api/v1/tenders/{id}` - 获取项目详情
- `PUT /api/v1/tenders/{id}` - 更新项目
- `DELETE /api/v1/tenders/{id}` - 删除项目

### 知识库
- `GET /api/v1/knowledge` - 获取知识列表
- `POST /api/v1/knowledge` - 创建知识条目
- `POST /api/v1/knowledge/search` - 搜索知识
- `POST /api/v1/knowledge/upload` - 上传文档

### 对话
- `GET /api/v1/chat` - 获取对话列表
- `POST /api/v1/chat` - 创建对话
- `POST /api/v1/chat/{id}/messages` - 发送消息

### 模板
- `GET /api/v1/templates` - 获取模板列表
- `POST /api/v1/templates` - 创建模板

## 开发指南

### 代码规范

- 前端使用 ESLint + Prettier
- 后端使用 Black + isort
- 提交前运行 `npm run lint` 和 `npm run typecheck`

### 添加新功能

1. 在 `packages/shared` 中定义类型
2. 在 `apps/api` 中创建数据库模型和API路由
3. 在 `apps/web` 中创建前端页面和组件

### 数据库迁移

```bash
# 创建迁移
alembic revision --autogenerate -m "description"

# 运行迁移
alembic upgrade head

# 回滚迁移
alembic downgrade -1
```

## 部署

### Docker 部署

```bash
# 构建镜像
docker build -t bidmaster-api ./apps/api
docker build -t bidmaster-web ./apps/web

# 运行容器
docker run -d -p 8000:8000 bidmaster-api
docker run -d -p 3000:3000 bidmaster-web
```

### 生产环境注意事项

1. 修改 `SECRET_KEY` 为强随机密钥
2. 配置 HTTPS
3. 使用 PostgreSQL 而非 SQLite
4. 配置 Redis 缓存
5. 使用 MinIO 对象存储
6. 配置日志和监控

## 打包为独立EXE

### 方式一：使用打包脚本（推荐）

```bash
# 进入desktop目录
cd apps/desktop

# 安装依赖并打包
python build_exe.py --build
```

打包完成后，exe文件位于 `apps/desktop/dist/BidMaster-AI/BidMaster-AI.exe`

### 方式二：手动打包

```bash
# 1. 构建前端静态文件
cd apps/web
npm run build

# 2. 创建虚拟环境并安装依赖
cd ../api
python -m venv ../../.venv
.venv\Scripts\pip install -r requirements.txt

# 3. 安装PyInstaller
.venv\Scripts\pip install pyinstaller

# 4. 打包
pyinstaller --onefile --name BidMaster-AI launcher.py
```

### 方式三：Tauri桌面应用（可选）

如果需要更专业的桌面应用体验，可以使用Tauri：

```bash
cd apps/desktop
npm install
npm run build
```

### 独立EXE运行说明

1. 双击 `BidMaster-AI.exe` 启动应用
2. 应用会自动：
   - 初始化SQLite数据库
   - 启动后端服务（端口8000）
   - 启动前端静态服务器（端口3000）
   - 打开浏览器访问
3. 首次运行会自动创建数据库和默认用户

### 数据库存储位置

独立EXE版本使用SQLite数据库，数据库文件位于：
- Windows: 应用程序同目录下的 `data/bidmaster.db`

## 许可证

MIT License
