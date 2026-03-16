"""
AI配置路由
处理用户AI模型配置
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status

from app.services.auth_service import get_current_user
from app.core.config import get_user_ai_config, save_user_ai_config, get_ai_config_for_user
from app.models.models import User

router = APIRouter()


class AIConfigUpdate(BaseModel):
    """AI配置更新请求"""
    provider: str
    api_key: str
    model: str
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4000


class AIConfigResponse(BaseModel):
    """AI配置响应"""
    provider: str
    model: str
    base_url: Optional[str] = None
    temperature: float
    max_tokens: int
    has_api_key: bool


@router.get("/ai", response_model=AIConfigResponse)
async def get_ai_config(current_user: User = Depends(get_current_user)):
    """
    获取当前用户的AI配置
    """
    config = get_ai_config_for_user(current_user.id)
    
    return {
        "provider": config["provider"],
        "model": config["model"],
        "base_url": config["base_url"],
        "temperature": config["temperature"],
        "max_tokens": config["max_tokens"],
        "has_api_key": bool(config["api_key"])
    }


@router.put("/ai", response_model=AIConfigResponse)
async def update_ai_config(
    config_data: AIConfigUpdate,
    current_user: User = Depends(get_current_user)
):
    """
    更新用户的AI配置
    """
    if not config_data.api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="API Key不能为空"
        )
    
    # 验证provider并设置对应的base_url
    base_url = config_data.base_url
    if config_data.provider == "deepseek" and not base_url:
        base_url = "https://api.deepseek.com/v1"
    elif config_data.provider == "kimi" and not base_url:
        base_url = "https://api.moonshot.cn/v1"
    elif config_data.provider == "openai" and not base_url:
        base_url = "https://api.openai.com/v1"
    
    config = {
        "provider": config_data.provider,
        "api_key": config_data.api_key,
        "model": config_data.model,
        "base_url": base_url,
        "temperature": config_data.temperature,
        "max_tokens": config_data.max_tokens
    }
    
    save_user_ai_config(current_user.id, config)
    
    return {
        "provider": config["provider"],
        "model": config["model"],
        "base_url": config["base_url"],
        "temperature": config["temperature"],
        "max_tokens": config["max_tokens"],
        "has_api_key": True
    }


@router.delete("/ai", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ai_config(current_user: User = Depends(get_current_user)):
    """
    删除用户的自定义AI配置，恢复使用系统默认配置
    """
    # 保存一个空配置会清除用户配置
    save_user_ai_config(current_user.id, {})


@router.post("/ai/test")
async def test_ai_config(
    config_data: AIConfigUpdate,
    current_user: User = Depends(get_current_user)
):
    """
    测试AI配置是否有效
    """
    try:
        from openai import OpenAI
        
        # 临时创建客户端测试
        base_url = config_data.base_url
        if config_data.provider == "deepseek" and not base_url:
            base_url = "https://api.deepseek.com/v1"
        elif config_data.provider == "kimi" and not base_url:
            base_url = "https://api.moonshot.cn/v1"
        
        client = OpenAI(
            api_key=config_data.api_key,
            base_url=base_url or "https://api.openai.com/v1"
        )
        
        # 发送测试请求
        response = client.chat.completions.create(
            model=config_data.model,
            messages=[{"role": "user", "content": "你好"}],
            max_tokens=10
        )
        
        return {
            "success": True,
            "message": "连接成功",
            "model": response.model
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"连接失败: {str(e)}"
        }
