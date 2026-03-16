"""
文档路由
处理招标文件上传和解析
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
import os
import shutil
from pathlib import Path
from datetime import datetime

from app.database.database import get_db
from app.models.models import TenderDocument, Tender, DocumentStatus, DocumentType
from app.schemas.schemas import (
    TenderDocumentResponse,
    PaginatedResponse,
    MessageResponse,
    UploadResponse
)
from app.services.auth_service import get_current_user
from app.services.parser import get_document_parser
from app.models.models import User
from app.core.config import settings

router = APIRouter()


def get_document_type(filename: str) -> DocumentType:
    """根据文件名获取文档类型"""
    ext = Path(filename).suffix.lower()
    type_map = {
        '.pdf': DocumentType.PDF,
        '.docx': DocumentType.WORD,
        '.doc': DocumentType.WORD,
        '.xlsx': DocumentType.EXCEL,
        '.xls': DocumentType.EXCEL,
        '.pptx': DocumentType.POWERPOINT,
        '.ppt': DocumentType.POWERPOINT,
        '.png': DocumentType.IMAGE,
        '.jpg': DocumentType.IMAGE,
        '.jpeg': DocumentType.IMAGE,
    }
    return type_map.get(ext, DocumentType.TEXT)


@router.get("", response_model=PaginatedResponse)
async def list_documents(
    tender_id: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取文档列表
    """
    query = db.query(TenderDocument)
    
    if tender_id:
        # 验证招标项目归属
        tender = db.query(Tender).filter(
            Tender.id == tender_id,
            Tender.created_by == current_user.id
        ).first()
        
        if not tender:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="招标项目不存在"
            )
        
        query = query.filter(TenderDocument.tender_id == tender_id)
    else:
        # 只返回用户上传的文档
        query = query.join(Tender).filter(Tender.created_by == current_user.id)
    
    total = query.count()
    documents = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": documents,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


@router.post("/upload", response_model=TenderDocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    tender_id: str = Query(...),
    title: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    上传招标文件
    """
    # 验证招标项目归属
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    # 检查文件大小
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件大小超过限制 ({settings.MAX_FILE_SIZE // 1024 // 1024}MB)"
        )
    
    # 检查文件扩展名
    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型: {ext}"
        )
    
    # 保存文件
    upload_dir = Path(settings.UPLOAD_DIR) / "tenders" / tender_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = upload_dir / file.filename
    
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    finally:
        file.file.close()
    
    # 创建文档记录
    document_type = get_document_type(file.filename)
    document = TenderDocument(
        tender_id=tender_id,
        title=title or file.filename,
        file_name=file.filename,
        file_path=str(file_path),
        file_size=file_size,
        document_type=document_type,
        status=DocumentStatus.PENDING,
        uploaded_by=current_user.id
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    # 异步解析文档
    try:
        parser = get_document_parser()
        parsed = await parser.parse(str(file_path))
        
        document.extracted_text = parsed.get("text", "")
        document.page_count = parsed.get("page_count")
        document.doc_metadata = parsed.get("metadata", {})
        document.status = DocumentStatus.COMPLETED
        document.processed_at = datetime.utcnow()
        
        db.commit()
    except Exception as e:
        document.status = DocumentStatus.FAILED
        document.doc_metadata = {"error": str(e)}
        db.commit()
        print(f"Document parsing failed: {e}")
    
    return document


@router.get("/{document_id}", response_model=TenderDocumentResponse)
async def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取文档详情
    """
    document = db.query(TenderDocument).join(Tender).filter(
        TenderDocument.id == document_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )
    
    return document


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除文档
    """
    document = db.query(TenderDocument).join(Tender).filter(
        TenderDocument.id == document_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )
    
    # 删除物理文件
    try:
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
    except Exception as e:
        print(f"Failed to delete file: {e}")
    
    # 删除数据库记录
    db.delete(document)
    db.commit()
    
    return MessageResponse(message="文档已删除")


@router.post("/{document_id}/reparse", response_model=TenderDocumentResponse)
async def reparse_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    重新解析文档
    """
    document = db.query(TenderDocument).join(Tender).filter(
        TenderDocument.id == document_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文档不存在"
        )
    
    if not os.path.exists(document.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="源文件不存在"
        )
    
    # 重新解析
    document.status = DocumentStatus.PROCESSING
    db.commit()
    
    try:
        parser = get_document_parser()
        parsed = await parser.parse(document.file_path)
        
        document.extracted_text = parsed.get("text", "")
        document.page_count = parsed.get("page_count")
        document.doc_metadata = parsed.get("metadata", {})
        document.status = DocumentStatus.COMPLETED
        document.processed_at = datetime.utcnow()
        
        db.commit()
    except Exception as e:
        document.status = DocumentStatus.FAILED
        document.doc_metadata = {"error": str(e)}
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文档解析失败: {str(e)}"
        )
    
    return document
