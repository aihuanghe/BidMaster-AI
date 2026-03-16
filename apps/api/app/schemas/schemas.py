"""
Pydantic Schema 定义
用于API请求/响应的数据验证和序列化
"""

from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional, Any
from datetime import datetime
from enum import Enum


# ==================== 基础类型 ====================

class PaginationParams(BaseModel):
    """分页参数"""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PaginatedResponse(BaseModel):
    """分页响应"""
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


# ==================== 用户 Schema ====================

class UserBase(BaseModel):
    """用户基础字段"""
    email: EmailStr
    username: str
    full_name: Optional[str] = None


class UserCreate(UserBase):
    """用户创建请求"""
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    """用户更新请求"""
    full_name: Optional[str] = None
    avatar: Optional[str] = None


class UserResponse(UserBase):
    """用户响应"""
    id: str
    avatar: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """JWT Token"""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token数据"""
    user_id: Optional[str] = None


# ==================== 招标项目 Schema ====================

class TenderBase(BaseModel):
    """招标项目基础字段"""
    title: str = Field(max_length=500)
    project_name: str = Field(max_length=500)
    project_number: Optional[str] = None
    description: Optional[str] = None
    budget: Optional[float] = None
    deadline: Optional[datetime] = None
    tags: List[str] = []
    requirements: Optional[str] = None


class TenderCreate(TenderBase):
    """招标项目创建请求"""
    pass


class TenderUpdate(BaseModel):
    """招标项目更新请求"""
    title: Optional[str] = None
    project_name: Optional[str] = None
    project_number: Optional[str] = None
    description: Optional[str] = None
    budget: Optional[float] = None
    deadline: Optional[datetime] = None
    status: Optional[str] = None
    tags: Optional[List[str]] = None
    requirements: Optional[str] = None


class TenderResponse(TenderBase):
    """招标项目响应"""
    id: str
    status: str
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TenderDetailResponse(TenderResponse):
    """招标项目详情响应（含文档和章节）"""
    documents: List[Any] = []
    sections: List[Any] = []


# ==================== 招标文件 Schema ====================

class TenderDocumentBase(BaseModel):
    """招标文件基础字段"""
    title: str
    file_name: str


class TenderDocumentResponse(TenderDocumentBase):
    """招标文件响应"""
    id: str
    tender_id: str
    file_path: str
    file_size: Optional[int] = None
    document_type: Optional[str] = None
    status: str
    page_count: Optional[int] = None
    extracted_text: Optional[str] = None
    doc_metadata: Optional[dict] = None
    uploaded_by: str
    uploaded_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== 投标章节 Schema ====================

class BidSectionBase(BaseModel):
    """投标章节基础字段"""
    title: str
    order: int = 0
    parent_id: Optional[str] = None


class BidSectionCreate(BidSectionBase):
    """投标章节创建请求"""
    tender_id: str


class BidSectionUpdate(BaseModel):
    """投标章节更新请求"""
    title: Optional[str] = None
    content: Optional[str] = None
    order: Optional[int] = None


class BidSectionResponse(BidSectionBase):
    """投标章节响应"""
    id: str
    tender_id: str
    content: Optional[str] = None
    status: str
    citations: List[dict] = []
    generated_by: Optional[str] = None
    generated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GenerateSectionRequest(BaseModel):
    """生成章节内容请求"""
    prompt: Optional[str] = None
    context: Optional[str] = None


# ==================== 知识库 Schema ====================

class KnowledgeBase(BaseModel):
    """知识库基础字段"""
    title: str = Field(max_length=500)
    content: str
    summary: Optional[str] = None
    type: str = "document"
    tags: List[str] = []


class KnowledgeCreate(KnowledgeBase):
    """知识库创建请求"""
    file_path: Optional[str] = None


class KnowledgeUpdate(BaseModel):
    """知识库更新请求"""
    title: Optional[str] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None
    tags: Optional[List[str]] = None


class KnowledgeResponse(KnowledgeBase):
    """知识库响应"""
    id: str
    status: str
    file_path: Optional[str] = None
    metadata: Optional[dict] = None
    vector_id: Optional[str] = None
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeSearchRequest(BaseModel):
    """知识库搜索请求"""
    query: str
    top_k: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchResponse(BaseModel):
    """知识库搜索响应"""
    results: List[dict]
    total: int


# ==================== 对话 Schema ====================

class ConversationBase(BaseModel):
    """对话基础字段"""
    title: str


class ConversationCreate(ConversationBase):
    """对话创建请求"""
    tender_id: str


class ConversationResponse(ConversationBase):
    """对话响应"""
    id: str
    tender_id: str
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConversationDetailResponse(ConversationResponse):
    """对话详情响应（含消息）"""
    messages: List["ChatMessageResponse"] = []


class ChatMessageBase(BaseModel):
    """聊天消息基础字段"""
    content: str


class ChatMessageCreate(ChatMessageBase):
    """聊天消息创建请求"""
    conversation_id: str


class ChatMessageResponse(ChatMessageBase):
    """聊天消息响应"""
    id: str
    conversation_id: str
    role: str
    citations: List[dict] = []
    created_at: datetime

    class Config:
        from_attributes = True


class SendMessageRequest(BaseModel):
    """发送消息请求"""
    content: str


class ChatResponse(BaseModel):
    """聊天响应"""
    message: ChatMessageResponse
    citations: List[dict] = []


# ==================== 模板 Schema ====================

class TemplateBase(BaseModel):
    """模板基础字段"""
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None
    sections: List[dict] = []
    variables: List[dict] = []


class TemplateCreate(TemplateBase):
    """模板创建请求"""
    is_public: bool = False


class TemplateUpdate(BaseModel):
    """模板更新请求"""
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None
    sections: Optional[List[dict]] = None
    variables: Optional[List[dict]] = None
    is_public: Optional[bool] = None


class TemplateResponse(TemplateBase):
    """模板响应"""
    id: str
    is_public: bool
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ==================== 文档上传 Schema ====================

class UploadResponse(BaseModel):
    """文件上传响应"""
    file_id: str
    file_name: str
    file_path: str
    file_size: int
    file_type: str


# ==================== 通用响应 ====================

class MessageResponse(BaseModel):
    """通用消息响应"""
    message: str
    success: bool = True


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: Optional[str] = None


# 更新 forward ref
ConversationDetailResponse.model_rebuild()


# ==================== 招标文件 Schema ====================

class TenderDocumentListResponse(BaseModel):
    """招标文件列表响应"""
    items: List[Any]
    total: int


class TenderAnalysisResponse(BaseModel):
    """招标文件分析响应"""
    tender_id: str
    status: str  # pending, analyzing, completed
    message: Optional[str] = None
    data: Optional[Any] = None


class ChecklistItem(BaseModel):
    """检查清单项"""
    id: str
    category: str
    item: str
    requirement: str
    is_met: bool = False
    notes: Optional[str] = None


class ChecklistResponse(BaseModel):
    """检查清单响应"""
    items: List[ChecklistItem]
    total: int
