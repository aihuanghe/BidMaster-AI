"""
招标文件管理路由
处理招标文件的上传、解析和管理
"""

import os
import shutil
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session
from pathlib import Path
import uuid

from app.database.database import get_db
from app.models.models import Tender, TenderDocument, DocumentStatus, DocumentType, User
from app.schemas.schemas import (
    TenderDocumentResponse,
    TenderDocumentListResponse,
    TenderAnalysisResponse,
    MessageResponse
)
from app.services.auth_service import get_current_user
from app.services.parser import get_document_parser
from app.services.tender_parser import get_tender_parser, TenderAnalysisResult
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["招标文件管理"])


@router.post("/{tender_id}/analyze-debug")
async def analyze_tender_debug(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """调试用：同步分析招标文件，立即返回结果或错误"""
    import traceback
    
    try:
        tender = db.query(Tender).filter(
            Tender.id == tender_id,
            Tender.created_by == current_user.id
        ).first()
        
        if not tender:
            raise HTTPException(status_code=404, detail="招标项目不存在")
        
        documents = db.query(TenderDocument).filter(
            TenderDocument.tender_id == tender_id,
            TenderDocument.status == DocumentStatus.COMPLETED
        ).all()
        
        if not documents:
            raise HTTPException(status_code=400, detail="没有已解析的文档")
        
        docs_data = []
        for doc in documents:
            docs_data.append({
                "id": doc.id,
                "title": doc.title,
                "extracted_text": doc.extracted_text or "",
                "page_count": doc.doc_metadata.get("page_count", 1) if doc.doc_metadata else 1
            })
        
        from app.services.tender_parser import get_tender_parser
        
        # 尝试获取用户配置的LLM客户端
        from app.core.config import get_ai_config_for_user
        llm_client = None
        model_name = None
        try:
            user_id = str(current_user.id)  # 确保是字符串
            ai_config = get_ai_config_for_user(user_id)
            logger.info(f"用户配置: {ai_config}")
            if ai_config.get("api_key"):
                from openai import AsyncOpenAI
                llm_client = AsyncOpenAI(
                    api_key=ai_config["api_key"],
                    base_url=ai_config.get("base_url", "https://api.openai.com/v1")
                )
                model_name = ai_config.get("model", "deepseek-chat")
                logger.info(f"LLM客户端已创建, base_url: {ai_config.get('base_url')}, model: {model_name}")
        except Exception as e:
            logger.warning(f"获取LLM客户端失败: {e}")
        
        parser = get_tender_parser(llm_client=llm_client, model=model_name)
        
        result = await parser.parse(
            tender_id=tender_id,
            documents=docs_data,
            use_llm=True
        )
        
        analysis_json = result.model_dump_json()
        tender.requirements = analysis_json
        db.commit()
        
        return {
            "success": True,
            "has_llm_client": llm_client is not None,
            "result": result.model_dump()
        }
        
    except Exception as e:
        error_detail = traceback.format_exc()
        logger.error(f"分析失败: {e}\n{error_detail}")
        return {
            "success": False,
            "error": str(e),
            "traceback": error_detail
        }


def get_upload_dir() -> Path:
    """获取上传目录"""
    upload_dir = Path(settings.UPLOAD_DIR) / "tenders"
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


@router.post("/{tender_id}/upload", response_model=TenderDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_tender_document(
    tender_id: str,
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    上传招标文件
    """
    # 验证招标项目存在
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    # 验证文件类型
    allowed_extensions = {'.pdf', '.docx', '.doc', '.xlsx', '.xls'}
    file_ext = Path(file.filename).suffix.lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型: {file_ext}。支持: {', '.join(allowed_extensions)}"
        )
    
    # 生成唯一文件名
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = get_upload_dir() / unique_filename
    
    # 确定文档类型
    doc_type_map = {
        '.pdf': DocumentType.PDF,
        '.docx': DocumentType.WORD,
        '.doc': DocumentType.WORD,
        '.xlsx': DocumentType.EXCEL,
        '.xls': DocumentType.EXCEL,
    }
    
    try:
        # 保存文件
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # 获取文件大小
        file_size = file_path.stat().st_size
    except Exception as e:
        file.file.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存文件失败: {str(e)}"
        )
    finally:
        file.file.close()
    
    # 创建文档记录
    document = TenderDocument(
        tender_id=tender_id,
        title=file.filename,
        file_name=unique_filename,
        file_path=str(file_path),
        file_size=file_size,
        document_type=doc_type_map.get(file_ext, DocumentType.PDF),
        status=DocumentStatus.PENDING,
        uploaded_by=current_user.id
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    # 异步解析文档
    background_tasks.add_task(
        parse_tender_document,
        document_id=document.id,
        file_path=str(file_path)
    )
    
    return document


async def parse_tender_document(document_id: str, file_path: str):
    """
    异步解析招标文件
    """
    from app.database.database import SessionLocal
    from app.services.parser import get_document_parser
    from sqlalchemy.sql import func
    
    db = SessionLocal()
    
    try:
        # 更新状态为处理中
        document = db.query(TenderDocument).filter(TenderDocument.id == document_id).first()
        if not document:
            return
        
        document.status = DocumentStatus.PROCESSING
        db.commit()
        
        # 解析文档
        parser = get_document_parser()
        parsed = await parser.parse(file_path)
        
        # 更新文档信息 - parser返回的是dict
        document.extracted_text = parsed.get("text", "")
        document.status = DocumentStatus.COMPLETED
        document.processed_at = func.now()
        
        # 保存解析元数据
        document.doc_metadata = {
            "page_count": parsed.get("page_count"),
            "metadata": parsed.get("metadata", {})
        }
        
        db.commit()
        
        logger.info(f"Document {document_id} parsed successfully")
        
    except Exception as e:
        logger.error(f"Failed to parse document {document_id}: {e}")
        
        # 更新状态为失败
        document = db.query(TenderDocument).filter(TenderDocument.id == document_id).first()
        if document:
            document.status = DocumentStatus.FAILED
            db.commit()
    
    finally:
        db.close()


@router.get("/{tender_id}/documents", response_model=TenderDocumentListResponse)
async def list_tender_documents(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取招标项目的所有文档
    """
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    documents = db.query(TenderDocument).filter(
        TenderDocument.tender_id == tender_id
    ).order_by(TenderDocument.uploaded_at.desc()).all()
    
    return {
        "items": [TenderDocumentResponse.model_validate(doc) for doc in documents],
        "total": len(documents)
    }


@router.get("/{document_id}", response_model=TenderDocumentResponse)
async def get_tender_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取招标文件详情
    """
    document = db.query(TenderDocument).filter(TenderDocument.id == document_id).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标文件不存在"
        )
    
    # 验证权限
    tender = db.query(Tender).filter(
        Tender.id == document.tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此文档"
        )
    
    return document


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_tender_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除招标文件
    """
    document = db.query(TenderDocument).filter(TenderDocument.id == document_id).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标文件不存在"
        )
    
    # 验证权限
    tender = db.query(Tender).filter(
        Tender.id == document.tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限删除此文档"
        )
    
    # 删除文件
    try:
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
    except Exception as e:
        logger.warning(f"Failed to delete file: {e}")
    
    # 删除记录
    db.delete(document)
    db.commit()
    
    return MessageResponse(message="招标文件已删除")


@router.post("/{tender_id}/analyze", response_model=TenderAnalysisResponse)
async def analyze_tender_documents(
    tender_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    分析招标项目所有文档
    提取评分标准、需求条款、时间节点等
    """
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    # 获取已解析的文档
    documents = db.query(TenderDocument).filter(
        TenderDocument.tender_id == tender_id,
        TenderDocument.status == DocumentStatus.COMPLETED
    ).all()
    
    if not documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="没有已解析的文档，请先上传并等待解析完成"
        )
    
    # 准备文档数据
    docs_data = []
    for doc in documents:
        docs_data.append({
            "id": doc.id,
            "title": doc.title,
            "extracted_text": doc.extracted_text or "",
            "page_count": doc.doc_metadata.get("page_count", 1) if doc.doc_metadata else 1
        })
    
    # 异步分析
    background_tasks.add_task(
        analyze_tender_task,
        tender_id=tender_id,
        docs_data=docs_data
    )
    
    return {
        "tender_id": tender_id,
        "status": "analyzing",
        "message": "分析任务已启动，请稍后查看结果"
    }


async def analyze_tender_task(tender_id: str, docs_data: List[dict]):
    """
    执行招标文件分析任务
    """
    from app.database.database import SessionLocal
    from app.services.tender_parser import get_tender_parser
    import json
    
    db = SessionLocal()
    
    try:
        # 获取解析器（不使用LLM，避免API调用失败）
        parser = get_tender_parser()
        
        # 执行分析（暂时不用LLM）
        analysis_result = await parser.parse(
            tender_id=tender_id,
            documents=docs_data,
            use_llm=False
        )
        
        # 保存分析结果到招标项目
        tender = db.query(Tender).filter(Tender.id == tender_id).first()
        if tender:
            # 将分析结果保存为JSON
            analysis_json = analysis_result.model_dump_json()
            
            # 保存到requirements字段（临时）
            # 建议新增专门的分析结果字段
            tender.requirements = analysis_json
            
            db.commit()
        
        logger.info(f"Tender {tender_id} analyzed successfully")
        
    except Exception as e:
        logger.error(f"Failed to analyze tender {tender_id}: {e}")
    
    finally:
        db.close()


@router.get("/{tender_id}/analysis", response_model=TenderAnalysisResponse)
async def get_tender_analysis(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取招标项目分析结果
    """
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    if not tender.requirements:
        return {
            "tender_id": tender_id,
            "status": "pending",
            "message": "尚未完成分析，请先调用分析接口"
        }
    
    # 解析JSON结果
    import json
    try:
        analysis_data = json.loads(tender.requirements)
    except:
        analysis_data = {"raw": tender.requirements}
    
    return {
        "tender_id": tender_id,
        "status": "completed",
        "data": analysis_data
    }


@router.get("/{tender_id}/checklist")
async def get_tender_checklist(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取投标检查清单
    """
    tender = db.query(Tender).filter(
        Tender.id == tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    # 如果有分析结果，提取清单
    if tender.requirements:
        import json
        try:
            analysis_data = json.loads(tender.requirements)
            checklist = analysis_data.get("checklist", [])
            return {"items": checklist, "total": len(checklist)}
        except:
            pass
    
    return {"items": [], "total": 0}


# 添加缺失的import
from sqlalchemy.sql import func
