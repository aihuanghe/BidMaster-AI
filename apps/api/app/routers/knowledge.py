"""
知识库路由
处理知识库的CRUD和搜索功能
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
import os
import shutil
from pathlib import Path

from app.database.database import get_db
from app.models.models import KnowledgeItem, KnowledgeStatus, DocumentStatus, DocumentType
from app.schemas.schemas import (
    KnowledgeCreate,
    KnowledgeUpdate,
    KnowledgeResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    PaginatedResponse,
    MessageResponse,
    UploadResponse
)
from app.services.auth_service import get_current_user
from app.services.parser import get_document_parser
from app.services.rag_engine import get_rag_service
from app.models.models import User
from app.core.config import settings

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def list_knowledge(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    type_filter: str = Query(None, alias="type"),
    status_filter: str = Query(None, alias="status"),
    search: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取知识库条目列表（分页）
    """
    query = db.query(KnowledgeItem).filter(KnowledgeItem.created_by == current_user.id)
    
    # 按类型筛选
    if type_filter:
        query = query.filter(KnowledgeItem.type == type_filter)
    
    # 按状态筛选
    if status_filter:
        query = query.filter(KnowledgeItem.status == status_filter)
    
    # 按关键词搜索
    if search:
        query = query.filter(
            KnowledgeItem.title.ilike(f"%{search}%") |
            KnowledgeItem.content.ilike(f"%{search}%")
        )
    
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


@router.post("", response_model=KnowledgeResponse, status_code=status.HTTP_201_CREATED)
async def create_knowledge(
    knowledge_data: KnowledgeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    创建知识库条目
    """
    knowledge = KnowledgeItem(
        title=knowledge_data.title,
        content=knowledge_data.content,
        summary=knowledge_data.summary,
        type=knowledge_data.type,
        tags=knowledge_data.tags,
        file_path=knowledge_data.file_path,
        created_by=current_user.id
    )
    
    db.add(knowledge)
    db.commit()
    db.refresh(knowledge)
    
    # 异步添加到向量库
    try:
        rag_service = get_rag_service()
        await rag_service.add_document(
            doc_id=knowledge.id,
            content=knowledge.content,
            metadata={
                "title": knowledge.title,
                "type": knowledge.type,
                "created_by": current_user.id
            }
        )
        knowledge.vector_id = knowledge.id
        knowledge.status = KnowledgeStatus.ACTIVE
        db.commit()
    except Exception as e:
        print(f"Failed to add to vector store: {e}")
    
    return knowledge


@router.get("/{knowledge_id}", response_model=KnowledgeResponse)
async def get_knowledge(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取知识库条目详情
    """
    knowledge = db.query(KnowledgeItem).filter(
        KnowledgeItem.id == knowledge_id,
        KnowledgeItem.created_by == current_user.id
    ).first()
    
    if not knowledge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="知识库条目不存在"
        )
    
    return knowledge


@router.put("/{knowledge_id}", response_model=KnowledgeResponse)
async def update_knowledge(
    knowledge_id: str,
    knowledge_data: KnowledgeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    更新知识库条目
    """
    knowledge = db.query(KnowledgeItem).filter(
        KnowledgeItem.id == knowledge_id,
        KnowledgeItem.created_by == current_user.id
    ).first()
    
    if not knowledge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="知识库条目不存在"
        )
    
    update_data = knowledge_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(knowledge, field, value)
    
    db.commit()
    db.refresh(knowledge)
    
    # 如果内容更新，同步更新向量库
    if "content" in update_data or "title" in update_data:
        try:
            rag_service = get_rag_service()
            await rag_service.delete_document(knowledge_id)
            await rag_service.add_document(
                doc_id=knowledge.id,
                content=knowledge.content,
                metadata={
                    "title": knowledge.title,
                    "type": knowledge.type,
                    "created_by": current_user.id
                }
            )
        except Exception as e:
            print(f"Failed to update vector store: {e}")
    
    return knowledge


@router.delete("/{knowledge_id}", response_model=MessageResponse)
async def delete_knowledge(
    knowledge_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除知识库条目
    """
    knowledge = db.query(KnowledgeItem).filter(
        KnowledgeItem.id == knowledge_id,
        KnowledgeItem.created_by == current_user.id
    ).first()
    
    if not knowledge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="知识库条目不存在"
        )
    
    # 从向量库中删除
    try:
        rag_service = get_rag_service()
        await rag_service.delete_document(knowledge_id)
    except Exception as e:
        print(f"Failed to delete from vector store: {e}")
    
    db.delete(knowledge)
    db.commit()
    
    return MessageResponse(message="知识库条目已删除")


@router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    search_request: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user)
):
    """
    搜索知识库
    """
    try:
        rag_service = get_rag_service()
        results = await rag_service.search(
            query=search_request.query,
            top_k=search_request.top_k,
            filter_metadata={"created_by": current_user.id}
        )
        
        return {
            "results": results,
            "total": len(results)
        }
    except Exception as e:
        print(f"Search failed: {e}")
        return {
            "results": [],
            "total": 0
        }


@router.post("/upload", response_model=KnowledgeResponse)
async def upload_knowledge(
    file: UploadFile = File(...),
    title: str = Query(...),
    type: str = Query("document"),
    tags: str = Query("[]"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    上传文档并创建知识库条目
    """
    # 保存上传的文件
    upload_dir = Path(settings.UPLOAD_DIR) / "knowledge"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = upload_dir / file.filename
    
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    finally:
        file.file.close()
    
    # 解析文档
    parser = get_document_parser()
    try:
        parsed = await parser.parse(str(file_path))
        extracted_text = parsed.get("text", "")
    except Exception as e:
        extracted_text = ""
        print(f"Document parsing failed: {e}")
    
    # 创建知识库条目
    import json
    knowledge = KnowledgeItem(
        title=title,
        content=extracted_text,
        summary=extracted_text[:500] if extracted_text else None,
        type=type,
        tags=json.loads(tags) if tags != "[]" else [],
        file_path=str(file_path),
        status=KnowledgeStatus.ACTIVE,
        created_by=current_user.id
    )
    
    db.add(knowledge)
    db.commit()
    db.refresh(knowledge)
    
    # 添加到向量库
    try:
        rag_service = get_rag_service()
        await rag_service.add_document(
            doc_id=knowledge.id,
            content=knowledge.content,
            metadata={
                "title": knowledge.title,
                "type": knowledge.type,
                "created_by": current_user.id
            }
        )
        knowledge.vector_id = knowledge.id
        db.commit()
    except Exception as e:
        print(f"Failed to add to vector store: {e}")
    
    return knowledge
