"""
应用配置模块
定义所有环境变量和配置项
支持从前端配置AI模型
"""

import os
from pydantic_settings import BaseSettings
from typing import List, Optional, Dict, Any, ClassVar
from functools import lru_cache
import json


class Settings(BaseSettings):
    """应用配置类"""
    
    # 应用基础配置
    APP_NAME: str = "BidMaster AI"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # CORS配置
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000", 
        "http://localhost:3001", 
        "http://localhost:3005",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3005",
    ]
    
    # 数据库配置
    # 使用项目根目录的数据库
    DATABASE_URL: str = "sqlite:///D:/bidding_project/BidMaster-AI/bidmaster.db"
    
    # Redis配置 (可选)
    REDIS_URL: Optional[str] = None
    
    # JWT配置
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24小时
    
    # AI模型配置 - 默认值
    AI_PROVIDER: str = "openai"
    AI_API_KEY: str = ""
    AI_MODEL: str = "gpt-4"
    AI_BASE_URL: Optional[str] = None
    AI_TEMPERATURE: float = 0.7
    AI_MAX_TOKENS: int = 4000
    
    # 用户AI配置存储路径
    USER_AI_CONFIG_PATH: str = "./user_ai_config.json"
    
    # 向量数据库配置
    CHROMA_PERSIST_DIRECTORY: str = "./chroma_data"
    CHROMA_COLLECTION_NAME: str = "bidmaster_knowledge"
    
    # 文件存储配置
    STORAGE_TYPE: str = "local"  # local, minio
    UPLOAD_DIR: str = "./uploads"
    MINIO_ENDPOINT: Optional[str] = None
    MINIO_ACCESS_KEY: Optional[str] = None
    MINIO_SECRET_KEY: Optional[str] = None
    MINIO_BUCKET: str = "bidmaster"
    MINIO_SECURE: bool = False
    
    # 文档解析配置
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: List[str] = [".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".png", ".jpg", ".jpeg"]
    
    # Celery配置 (可选，使用Redis时需要)
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """获取配置实例（单例）"""
    return Settings()


def get_user_ai_config(user_id: str) -> Optional[Dict[str, Any]]:
    """获取用户自定义AI配置"""
    settings = get_settings()
    try:
        with open(settings.USER_AI_CONFIG_PATH, 'r', encoding='utf-8') as f:
            all_configs = json.load(f)
            return all_configs.get(user_id)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_user_ai_config(user_id: str, config: Dict[str, Any]) -> None:
    """保存用户自定义AI配置"""
    settings = get_settings()
    try:
        with open(settings.USER_AI_CONFIG_PATH, 'r', encoding='utf-8') as f:
            all_configs = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        all_configs = {}
    
    all_configs[user_id] = config
    
    with open(settings.USER_AI_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(all_configs, f, ensure_ascii=False, indent=2)


def get_ai_config_for_user(user_id: str) -> Dict[str, Any]:
    """获取用户可用的AI配置（优先使用用户配置，否则使用全局配置）"""
    settings = get_settings()
    
    user_config = get_user_ai_config(user_id)
    
    if user_config:
        return {
            "provider": user_config.get("provider", settings.AI_PROVIDER),
            "api_key": user_config.get("api_key", settings.AI_API_KEY),
            "model": user_config.get("model", settings.AI_MODEL),
            "base_url": user_config.get("base_url", settings.AI_BASE_URL),
            "temperature": user_config.get("temperature", settings.AI_TEMPERATURE),
            "max_tokens": user_config.get("max_tokens", settings.AI_MAX_TOKENS),
        }
    
    return {
        "provider": settings.AI_PROVIDER,
        "api_key": settings.AI_API_KEY,
        "model": settings.AI_MODEL,
        "base_url": settings.AI_BASE_URL,
        "temperature": settings.AI_TEMPERATURE,
        "max_tokens": settings.AI_MAX_TOKENS,
    }


settings = get_settings()
