"""
对话路由
处理对话会话和聊天消息
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import Conversation, ChatMessage, Tender, ChatRole
from app.schemas.schemas import (
    ConversationCreate,
    ConversationResponse,
    ConversationDetailResponse,
    ChatMessageCreate,
    ChatMessageResponse,
    ChatResponse,
    SendMessageRequest,
    PaginatedResponse,
    MessageResponse
)
from app.services.auth_service import get_current_user
from app.services.rag_engine import get_rag_service
from app.models.models import User

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def list_conversations(
    tender_id: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取对话列表
    """
    query = db.query(Conversation).filter(Conversation.created_by == current_user.id)
    
    if tender_id:
        query = query.filter(Conversation.tender_id == tender_id)
    
    total = query.count()
    conversations = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "items": conversations,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    conversation_data: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    创建对话会话
    """
    # 验证招标项目存在且属于当前用户
    tender = db.query(Tender).filter(
        Tender.id == conversation_data.tender_id,
        Tender.created_by == current_user.id
    ).first()
    
    if not tender:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="招标项目不存在"
        )
    
    conversation = Conversation(
        tender_id=conversation_data.tender_id,
        title=conversation_data.title,
        created_by=current_user.id
    )
    
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取对话详情（含消息）
    """
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.created_by == current_user.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="对话不存在"
        )
    
    return conversation


@router.delete("/{conversation_id}", response_model=MessageResponse)
async def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    删除对话
    """
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.created_by == current_user.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="对话不存在"
        )
    
    db.delete(conversation)
    db.commit()
    
    return MessageResponse(message="对话已删除")


@router.post("/{conversation_id}/messages", response_model=ChatMessageResponse)
async def send_message(
    conversation_id: str,
    message_data: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    发送消息
    """
    # 验证对话存在
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.created_by == current_user.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="对话不存在"
        )
    
    # 保存用户消息
    user_message = ChatMessage(
        conversation_id=conversation_id,
        role=ChatRole.USER,
        content=message_data.content
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)
    
    # 获取历史消息用于上下文
    history = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conversation_id
    ).order_by(ChatMessage.created_at).all()
    
    # 构建上下文
    context_parts = []
    for msg in history[:-1]:  # 排除当前消息
        role_label = "用户" if msg.role == ChatRole.USER else "助手"
        context_parts.append(f"{role_label}: {msg.content}")
    
    context = "\n\n".join(context_parts)
    
    # 搜索相关知识
    citations = []
    try:
        rag_service = get_rag_service()
        search_results = await rag_service.search(
            query=message_data.content,
            top_k=3
        )
        
        if search_results:
            context += "\n\n相关参考资料：\n"
            for i, result in enumerate(search_results, 1):
                context += f"\n[{i}] {result['content'][:500]}\n"
                citations.append({
                    "sourceId": result["id"],
                    "sourceTitle": result["metadata"].get("title", "未知来源"),
                    "excerpt": result["content"][:200],
                    "relevanceScore": result["score"]
                })
    except Exception as e:
        print(f"Search failed: {e}")
    
    # 生成回复
    try:
        rag_service = get_rag_service()
        response_text = await rag_service.generate_content(
            prompt=message_data.content,
            context=context
        )
    except Exception as e:
        response_text = f"抱歉，我无法生成回复: {str(e)}"
    
    # 保存助手消息
    assistant_message = ChatMessage(
        conversation_id=conversation_id,
        role=ChatRole.ASSISTANT,
        content=response_text,
        citations=citations
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)
    
    # 更新对话时间
    conversation.updated_at = user_message.created_at
    db.commit()
    
    return assistant_message


@router.post("/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: str,
    message_data: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    流式发送消息
    """
    from fastapi.responses import StreamingResponse
    
    # 验证对话存在
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.created_by == current_user.id
    ).first()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="对话不存在"
        )
    
    async def generate():
        try:
            rag_service = get_rag_service()
            
            # 获取历史消息
            history = db.query(ChatMessage).filter(
                ChatMessage.conversation_id == conversation_id
            ).order_by(ChatMessage.created_at).all()
            
            context_parts = []
            for msg in history:
                role_label = "用户" if msg.role == ChatRole.USER else "助手"
                context_parts.append(f"{role_label}: {msg.content}")
            
            context = "\n\n".join(context_parts)
            
            # 流式生成
            async for chunk in rag_service.stream_generate(
                prompt=message_data.content,
                context=context
            ):
                yield f"data: {chunk}\n\n"
            
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: Error: {str(e)}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )
