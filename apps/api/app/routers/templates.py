"""
模板路由
处理投标文件模板的CRUD操作
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import BidTemplate
from app.schemas.schemas import (
    TemplateCreate,
    TemplateUpdate,
    TemplateResponse,
    PaginatedResponse,
    MessageResponse
)
from app.services.auth_service import get_current_user
from app.models.models import User

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def list_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: str = Query(None),
    search: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取模板列表（分页）
    公开模板或用户自己创建的模板
    """
    query = db.query(BidTemplate).filter(
        (BidTemplate.created_by == current_user.id) | (BidTemplate.is_public == True)
    )
    
    if category:
        query = query.filter(BidTemplate.category == category)
    
    if search:
        query = query.filter(
            BidTemplate.name.ilike(f"%{search}%") |
            BidTemplate.description.ilike(f"%{search}%")
        )
    
    total = query.count()
    templates = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": templates,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    template_data: TemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    创建模板
    """
    template = BidTemplate(
        name=template_data.name,
        description=template_data.description,
        category=template_data.category,
        content=template_data.content,
        sections=template_data.sections,
        variables=template_data.variables,
        is_public=template_data.is_public,
        created_by=current_user.id
    )
    
    db.add(template)
    db.commit()
    db.refresh(template)
    
    return template


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取模板详情
    """
    template = db.query(BidTemplate).filter(BidTemplate.id == template_id).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="模板不存在"
        )
    
    # 检查权限
    if not template.is_public and template.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此模板"
        )
    
    return template


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: str,
    template_data: TemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    更新模板
    """
    template = db.query(BidTemplate).filter(
        BidTemplate.id == template_id,
        BidTemplate.created_by == current_user.id
    ).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="模板不存在"
        )
    
    update_data = template_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(template, field, value)
    
    db.commit()
    db.refresh(template)
    
    return template


@router.delete("/{template_id}", response_model=MessageResponse)
async def delete_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除模板
    """
    template = db.query(BidTemplate).filter(
        BidTemplate.id == template_id,
        BidTemplate.created_by == current_user.id
    ).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="模板不存在"
        )
    
    db.delete(template)
    db.commit()
    
    return MessageResponse(message="模板已删除")


@router.get("/categories/list")
async def list_categories(
    db: Session = Depends(get_db)
):
    """
    获取所有模板分类
    """
    categories = db.query(BidTemplate.category).distinct().filter(
        BidTemplate.category != None
    ).all()
    
    return [c[0] for c in categories if c[0]]
