"""
招标项目路由
处理招标项目的CRUD操作
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import Tender, BidSection, TenderStatus
from app.schemas.schemas import (
    TenderCreate,
    TenderUpdate,
    TenderResponse,
    TenderDetailResponse,
    BidSectionCreate,
    BidSectionUpdate,
    BidSectionResponse,
    PaginatedResponse,
    MessageResponse
)
from app.services.auth_service import get_current_user
from app.models.models import User

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def list_tenders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取招标项目列表
    """
    query = db.query(Tender).filter(Tender.created_by == current_user.id)
    
    total = query.count()
    tenders = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": [TenderResponse.model_validate(t) for t in tenders],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


@router.get("/simple")
async def list_tenders_simple(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """简单测试端点"""
    tenders = db.query(Tender).filter(Tender.created_by == current_user.id).all()
    return {"count": len(tenders)}


@router.post("", response_model=TenderResponse, status_code=status.HTTP_201_CREATED)
async def create_tender(
    tender_data: TenderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    创建招标项目
    """
    tender = Tender(
        title=tender_data.title,
        project_name=tender_data.project_name,
        project_number=tender_data.project_number,
        description=tender_data.description,
        budget=tender_data.budget,
        deadline=tender_data.deadline,
        tags=tender_data.tags,
        requirements=tender_data.requirements,
        created_by=current_user.id
    )
    
    db.add(tender)
    db.commit()
    db.refresh(tender)
    
    return tender


@router.get("/{tender_id}", response_model=TenderDetailResponse)
async def get_tender(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取招标项目详情
    """
    from app.models.models import TenderDocument, BidSection
    from app.schemas.schemas import TenderDocumentResponse, BidSectionResponse
    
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
    ).all()
    
    sections = db.query(BidSection).filter(
        BidSection.tender_id == tender_id,
        BidSection.parent_id == None
    ).order_by(BidSection.order).all()
    
    return {
        **TenderResponse.model_validate(tender).model_dump(),
        "documents": [TenderDocumentResponse.model_validate(doc).model_dump() for doc in documents],
        "sections": [BidSectionResponse.model_validate(sec).model_dump() for sec in sections]
    }


@router.put("/{tender_id}", response_model=TenderResponse)
async def update_tender(
    tender_id: str,
    tender_data: TenderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    更新招标项目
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
    
    # 更新字段
    update_data = tender_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(tender, field, value)
    
    db.commit()
    db.refresh(tender)
    
    return tender


@router.delete("/{tender_id}", response_model=MessageResponse)
async def delete_tender(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除招标项目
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
    
    db.delete(tender)
    db.commit()
    
    return MessageResponse(message="招标项目已删除")


# ==================== 投标章节路由 ====================

@router.get("/{tender_id}/sections", response_model=List[BidSectionResponse])
async def list_sections(
    tender_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取投标章节列表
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
    
    sections = db.query(BidSection).filter(
        BidSection.tender_id == tender_id,
        BidSection.parent_id == None  # 只获取顶级章节
    ).order_by(BidSection.order).all()
    
    return sections


@router.post("/{tender_id}/sections", response_model=BidSectionResponse, status_code=status.HTTP_201_CREATED)
async def create_section(
    tender_id: str,
    section_data: BidSectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    创建投标章节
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
    
    section = BidSection(
        tender_id=tender_id,
        title=section_data.title,
        order=section_data.order,
        parent_id=section_data.parent_id
    )
    
    db.add(section)
    db.commit()
    db.refresh(section)
    
    return section


@router.put("/{tender_id}/sections/{section_id}", response_model=BidSectionResponse)
async def update_section(
    tender_id: str,
    section_id: str,
    section_data: BidSectionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    更新投标章节
    """
    section = db.query(BidSection).filter(
        BidSection.id == section_id,
        BidSection.tender_id == tender_id
    ).first()
    
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投标章节不存在"
        )
    
    update_data = section_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(section, field, value)
    
    db.commit()
    db.refresh(section)
    
    return section


@router.delete("/{tender_id}/sections/{section_id}", response_model=MessageResponse)
async def delete_section(
    tender_id: str,
    section_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除投标章节
    """
    section = db.query(BidSection).filter(
        BidSection.id == section_id,
        BidSection.tender_id == tender_id
    ).first()
    
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投标章节不存在"
        )
    
    db.delete(section)
    db.commit()
    
    return MessageResponse(message="投标章节已删除")
