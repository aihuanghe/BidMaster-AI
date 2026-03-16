"""
数据库模型定义
遵循DDD领域驱动设计，包含所有业务实体
"""

from sqlalchemy import Column, String, Integer, Text, DateTime, Boolean, Float, ForeignKey, JSON, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum

from app.database.database import Base


def generate_uuid() -> str:
    """生成UUID"""
    return str(uuid.uuid4())


class TenderStatus(str, enum.Enum):
    """招标项目状态"""
    DRAFT = "draft"
    PUBLISHED = "published"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"
    ARCHIVED = "archived"


class BidSectionStatus(str, enum.Enum):
    """投标章节状态"""
    DRAFT = "draft"
    GENERATING = "generating"
    COMPLETED = "completed"
    REJECTED = "rejected"


class KnowledgeType(str, enum.Enum):
    """知识库条目类型"""
    DOCUMENT = "document"
    FAQ = "faq"
    TEMPLATE = "template"
    CASE = "case"
    POLICY = "policy"


class KnowledgeStatus(str, enum.Enum):
    """知识库条目状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    ACTIVE = "active"
    INACTIVE = "inactive"


class DocumentStatus(str, enum.Enum):
    """文档处理状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentType(str, enum.Enum):
    """文档类型"""
    PDF = "pdf"
    WORD = "word"
    EXCEL = "excel"
    POWERPOINT = "powerpoint"
    IMAGE = "image"
    TEXT = "text"


class ChatRole(str, enum.Enum):
    """聊天消息角色"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


# ==================== 用户模型 ====================

class User(Base):
    """用户模型"""
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(100))
    avatar = Column(String(500))
    role = Column(String(20), default="user")  # admin, user
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    tenders = relationship("Tender", back_populates="creator")
    knowledge_items = relationship("KnowledgeItem", back_populates="creator")
    conversations = relationship("Conversation", back_populates="user")


# ==================== 招标项目模型 ====================

class Tender(Base):
    """招标项目模型"""
    __tablename__ = "tenders"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(500), nullable=False)  # 招标标题
    project_name = Column(String(500), nullable=False)  # 项目名称
    project_number = Column(String(100))  # 项目编号
    description = Column(Text)  # 项目描述
    budget = Column(Float)  # 预算
    deadline = Column(DateTime(timezone=True))  # 截止时间
    status = Column(SQLEnum(TenderStatus), default=TenderStatus.DRAFT)
    tags = Column(JSON, default=list)  # 标签
    requirements = Column(Text)  # 招标要求
    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    creator = relationship("User", back_populates="tenders")
    documents = relationship("TenderDocument", back_populates="tender", cascade="all, delete-orphan")
    sections = relationship("BidSection", back_populates="tender", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="tender", cascade="all, delete-orphan")


class TenderDocument(Base):
    """招标文件模型"""
    __tablename__ = "tender_documents"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    tender_id = Column(String(36), ForeignKey("tenders.id"), nullable=False)
    title = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)
    document_type = Column(SQLEnum(DocumentType))
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.PENDING)
    page_count = Column(Integer)
    extracted_text = Column(Text)
    doc_metadata = Column(JSON)
    uploaded_by = Column(String(36), ForeignKey("users.id"))
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True))
    
    # 关系
    tender = relationship("Tender", back_populates="documents")


# ==================== 投标章节模型 ====================

class BidSection(Base):
    """投标章节模型"""
    __tablename__ = "bid_sections"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    tender_id = Column(String(36), ForeignKey("tenders.id"), nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    status = Column(SQLEnum(BidSectionStatus), default=BidSectionStatus.DRAFT)
    order = Column(Integer, default=0)
    parent_id = Column(String(36), ForeignKey("bid_sections.id"))
    citations = Column(JSON, default=list)  # 引用溯源
    generated_by = Column(String(36), ForeignKey("users.id"))
    generated_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    tender = relationship("Tender", back_populates="sections")
    parent = relationship("BidSection", remote_side=[id], backref="children")


# ==================== 知识库模型 ====================

class KnowledgeItem(Base):
    """知识库条目模型"""
    __tablename__ = "knowledge_items"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    summary = Column(Text)
    type = Column(SQLEnum(KnowledgeType), default=KnowledgeType.DOCUMENT)
    status = Column(SQLEnum(KnowledgeStatus), default=KnowledgeStatus.PENDING)
    tags = Column(JSON, default=list)
    file_path = Column(String(500))
    item_metadata = Column(JSON)
    vector_id = Column(String(36))  # 向量库ID
    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    creator = relationship("User", back_populates="knowledge_items")


# ==================== 对话模型 ====================

class Conversation(Base):
    """对话会话模型"""
    __tablename__ = "conversations"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    tender_id = Column(String(36), ForeignKey("tenders.id"), nullable=False)
    title = Column(String(500), nullable=False)
    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 关系
    tender = relationship("Tender", back_populates="conversations")
    user = relationship("User", back_populates="conversations")
    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")


class ChatMessage(Base):
    """聊天消息模型"""
    __tablename__ = "chat_messages"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False)
    role = Column(SQLEnum(ChatRole), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # 关系
    conversation = relationship("Conversation", back_populates="messages")


# ==================== 模板模型 ====================

class BidTemplate(Base):
    """投标模板模型"""
    __tablename__ = "bid_templates"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(String(100))
    content = Column(Text)
    sections = Column(JSON, default=list)  # 模板章节结构
    variables = Column(JSON, default=list)  # 模板变量
    is_public = Column(Boolean, default=False)
    created_by = Column(String(36), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
