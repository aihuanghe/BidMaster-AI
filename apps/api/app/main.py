"""
BidMaster AI - 投标文件辅助编写工具
FastAPI 后端应用入口
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.core.config import settings
from app.database.database import Base, engine
from app.routers import tenders, knowledge, chat, templates, documents, auth, tender_documents
from app.routers.settings import router as settings_router

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    启动时创建数据库表，关闭时清理资源
    """
    logger.info("Starting BidMaster API...")
    
    # 启动时创建数据库表
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")
    
    # 初始化向量存储
    try:
        from app.services.rag_engine import init_vector_store
        await init_vector_store()
        logger.info("Vector store initialized")
    except Exception as e:
        logger.warning(f"Vector store initialization skipped: {e}")
    
    yield
    
    # 关闭时清理资源
    logger.info("Shutting down BidMaster API...")


# 创建FastAPI应用
app = FastAPI(
    title="BidMaster AI API",
    description="投标文件辅助编写工具 - API接口",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router, prefix="/api/v1/auth", tags=["认证"])
app.include_router(settings_router, prefix="/api/v1/settings", tags=["设置"])
app.include_router(tenders.router, prefix="/api/v1/tenders", tags=["招标项目"])
app.include_router(knowledge.router, prefix="/api/v1/knowledge", tags=["知识库"])
app.include_router(chat.router, prefix="/api/v1/chat", tags=["对话"])
app.include_router(templates.router, prefix="/api/v1/templates", tags=["模板"])
app.include_router(documents.router, prefix="/api/v1/documents", tags=["文档"])
app.include_router(tender_documents.router, prefix="/api/v1/tender-documents", tags=["招标文件"])


@app.get("/")
async def root():
    """根路由"""
    return {
        "message": "Welcome to BidMaster AI API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
