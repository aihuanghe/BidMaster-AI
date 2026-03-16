"""
对话管理系统
管理多轮对话、意图识别、上下文追踪
"""

import json
import logging
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from collections import deque

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class MessageType(str, Enum):
    """消息类型"""
    GENERATE = "generate"  # 生成内容
    MODIFY = "modify"  # 修改内容
    QUERY = "query"  # 询问信息
    RETRIEVE = "retrieve"  # 检索资料
    GENERAL = "general"  # 一般对话


class Intent(BaseModel):
    """意图"""
    type: MessageType
    confidence: float
    entities: Dict[str, Any] = Field(default_factory=dict)
    original_text: str


class ChatContext(BaseModel):
    """对话上下文"""
    tender_id: str
    conversation_id: str
    current_section: Optional[str] = None
    generated_content_id: Optional[str] = None
    recent_references: List[str] = Field(default_factory=list)
    summary: Optional[str] = None


class ChatMessage(BaseModel):
    """聊天消息"""
    message_id: str
    conversation_id: str
    role: str  # user, assistant
    content: str
    intent: Optional[Intent] = None
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ChatManager:
    """对话管理器"""
    
    def __init__(
        self,
        llm_client=None,
        bid_generator=None,
        rag_service=None,
        tender_parser=None,
        max_history: int = 20
    ):
        self.llm_client = llm_client
        self.bid_generator = bid_generator
        self.rag_service = rag_service
        self.tender_parser = tender_parser
        self.max_history = max_history
        self._contexts: Dict[str, ChatContext] = {}
        self._message_cache: Dict[str, deque] = {}
        
        # 意图识别关键词
        self._intent_keywords = {
            MessageType.GENERATE: ["生成", "写", "创建", "编写", "制作", "生成"],
            MessageType.MODIFY: ["修改", "改", "调整", "优化", "完善", "增加", "减少"],
            MessageType.QUERY: ["什么", "怎么", "如何", "为什么", "请问", "查询"],
            MessageType.RETRIEVE: ["查找", "搜索", "找", "检索", "相关"],
        }
    
    async def process_message(
        self,
        conversation_id: str,
        tender_id: str,
        user_message: str,
        user_id: Optional[str] = None
    ) -> ChatMessage:
        """处理用户消息"""
        
        # 1. 获取或创建上下文
        context = self._get_or_create_context(conversation_id, tender_id)
        
        # 2. 获取对话历史
        history = self._get_message_history(conversation_id)
        
        # 3. 识别意图
        intent = self._recognize_intent(user_message, context)
        
        # 4. 根据意图处理
        response_content = ""
        citations = []
        
        try:
            if intent.type == MessageType.GENERATE:
                response_content, citations = await self._handle_generate(
                    user_message, intent, context
                )
            elif intent.type == MessageType.MODIFY:
                response_content, citations = await self._handle_modify(
                    user_message, intent, context, history
                )
            elif intent.type == MessageType.QUERY:
                response_content, citations = await self._handle_query(
                    user_message, intent, context
                )
            elif intent.type == MessageType.RETRIEVE:
                response_content, citations = await self._handle_retrieve(
                    user_message, intent, context
                )
            else:
                response_content, citations = await self._handle_general(
                    user_message, history
                )
            
            # 更新上下文
            context.recent_references = [c.get("source", "") for c in citations[:3]]
            
        except Exception as e:
            logger.error(f"Failed to process message: {e}")
            response_content = f"处理您的请求时发生错误: {str(e)}"
        
        # 5. 创建消息
        message = ChatMessage(
            message_id=f"msg_{datetime.utcnow().timestamp()}",
            conversation_id=conversation_id,
            role="assistant",
            content=response_content,
            intent=intent,
            citations=citations,
            metadata={"tender_id": tender_id}
        )
        
        # 6. 保存消息
        self._add_message(conversation_id, message)
        
        return message
    
    def _get_or_create_context(self, conversation_id: str, tender_id: str) -> ChatContext:
        """获取或创建上下文"""
        if conversation_id not in self._contexts:
            self._contexts[conversation_id] = ChatContext(
                tender_id=tender_id,
                conversation_id=conversation_id
            )
        return self._contexts[conversation_id]
    
    def _get_message_history(self, conversation_id: str) -> List[ChatMessage]:
        """获取消息历史"""
        if conversation_id in self._message_cache:
            return list(self._message_cache[conversation_id])
        return []
    
    def _add_message(self, conversation_id: str, message: ChatMessage):
        """添加消息到历史"""
        if conversation_id not in self._message_cache:
            self._message_cache[conversation_id] = deque(maxlen=self.max_history)
        
        self._message_cache[conversation_id].append(message)
    
    def _recognize_intent(self, text: str, context: ChatContext) -> Intent:
        """识别意图"""
        text_lower = text.lower()
        
        # 检查快捷命令
        if text.startswith("/"):
            return self._handle_command(text, context)
        
        # 检查@引用
        if "@" in text:
            return Intent(
                type=MessageType.GENERATE,
                confidence=0.8,
                entities={"has_reference": True},
                original_text=text
            )
        
        # 基于关键词识别
        scores = {t: 0 for t in MessageType}
        
        for msg_type, keywords in self._intent_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    scores[msg_type] += 1
        
        # 确定最高分数的意图
        max_type = max(scores, key=scores.get)
        max_score = scores[max_type]
        
        confidence = max_score / max(len(text) / 10, 1) if max_score > 0 else 0.5
        
        # 如果有当前章节上下文，倾向于生成/修改
        if context.current_section and confidence < 0.6:
            if any(k in text_lower for k in ["写", "生成", "修改"]):
                max_type = MessageType.GENERATE if "修改" not in text_lower else MessageType.MODIFY
                confidence = 0.7
        
        return Intent(
            type=max_type,
            confidence=min(confidence, 1.0),
            entities={},
            original_text=text
        )
    
    def _handle_command(self, text: str, context: ChatContext) -> Intent:
        """处理快捷命令"""
        command = text[1:].strip().lower()
        
        command_map = {
            "生成方案": MessageType.GENERATE,
            "检查清单": MessageType.GENERATE,
            "导出": MessageType.GENERATE,
            "查询": MessageType.QUERY,
            "检索": MessageType.RETRIEVE,
        }
        
        for cmd, msg_type in command_map.items():
            if cmd in command:
                return Intent(
                    type=msg_type,
                    confidence=1.0,
                    entities={"command": cmd},
                    original_text=text
                )
        
        return Intent(
            type=MessageType.GENERATE,
            confidence=0.5,
            original_text=text
        )
    
    async def _handle_generate(
        self,
        text: str,
        intent: Intent,
        context: ChatContext
    ) -> tuple[str, List[Dict[str, Any]]]:
        """处理生成请求"""
        
        # 提取生成目标
        target = self._extract_generation_target(text)
        
        if not self.bid_generator:
            return "生成服务暂不可用", []
        
        # 构建请求
        from app.services.bid_generator import GenerationRequest, GenerationType
        
        if "技术方案" in target or "方案" in target:
            request = GenerationRequest(
                type=GenerationType.TECHNICAL_SCHEME,
                tender_id=context.tender_id,
                title=target,
                context={"tender_id": context.tender_id}
            )
        elif "应答表" in target or "点对点" in target:
            request = GenerationRequest(
                type=GenerationType.RESPONSE_TABLE,
                tender_id=context.tender_id,
                title="点对点应答表"
            )
        elif "检查清单" in target or "清单" in target:
            request = GenerationRequest(
                type=GenerationType.CHECKLIST,
                tender_id=context.tender_id,
                title="投标检查清单"
            )
        else:
            request = GenerationRequest(
                type=GenerationType.SECTION,
                tender_id=context.tender_id,
                title=target,
                requirements=target
            )
        
        result = await self.bid_generator.generate(request)
        
        # 更新上下文
        context.current_section = result.title
        context.generated_content_id = result.content_id
        
        return result.content, result.citations
    
    async def _handle_modify(
        self,
        text: str,
        intent: Intent,
        context: ChatContext,
        history: List[ChatMessage]
    ) -> tuple[str, List[Dict[str, Any]]]:
        """处理修改请求"""
        
        if not context.generated_content_id:
            return "没有可修改的内容，请先生成内容", []
        
        if not self.bid_generator:
            return "修改服务暂不可用", []
        
        # 提取修改指令
        instruction = text
        
        result = await self.bid_generator.modify_content(
            content_id=context.generated_content_id,
            modification="general",
            instruction=instruction
        )
        
        return result.content, result.citations
    
    async def _handle_query(
        self,
        text: str,
        intent: Intent,
        context: ChatContext
    ) -> tuple[str, List[Dict[str, Any]]]:
        """处理询问请求"""
        
        # 从招标文件中查找答案
        if self.tender_parser:
            # 这里应该从已解析的招标文件中查询
            pass
        
        # 使用RAG检索
        if self.rag_service:
            results = await self.rag_service.search(
                query=text,
                top_k=3
            )
            
            if results:
                answer = "根据检索到的资料：\n\n"
                for r in results:
                    answer += f"- {r.get('content', '')[:200]}...\n\n"
                
                citations = [
                    {"source": r.get("metadata", {}).get("source_file", "知识库")}
                    for r in results
                ]
                
                return answer, citations
        
        return "抱歉，我无法找到相关信息", []
    
    async def _handle_retrieve(
        self,
        text: str,
        intent: Intent,
        context: ChatContext
    ) -> tuple[str, List[Dict[str, Any]]]:
        """处理检索请求"""
        
        if not self.rag_service:
            return "检索服务暂不可用", []
        
        # 提取检索关键词
        keywords = text.replace("查找", "").replace("搜索", "").replace("找", "").strip()
        
        results = await self.rag_service.search(
            query=keywords,
            top_k=5
        )
        
        if not results:
            return f"未找到与「{keywords}」相关的资料", []
        
        response = f"找到以下相关资料：\n\n"
        citations = []
        
        for i, r in enumerate(results, 1):
            content = r.get("content", "")[:150]
            source = r.get("metadata", {}).get("source_file", "知识库")
            
            response += f"**{i}. {source}**\n{content}...\n\n"
            citations.append({"source": source})
        
        return response, citations
    
    async def _handle_general(
        self,
        text: str,
        history: List[ChatMessage]
    ) -> tuple[str, List[Dict[str, Any]]]:
        """处理一般对话"""
        
        if not self.llm_client:
            return "对话服务暂不可用", []
        
        # 构建对话历史
        messages = [
            {"role": "system", "content": "你是一位专业的投标助手，擅长解答招投标相关问题。"}
        ]
        
        for msg in history[-5:]:
            messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        messages.append({"role": "user", "content": text})
        
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                temperature=0.7,
                max_tokens=1000
            )
            
            return response.choices[0].message.content, []
            
        except Exception as e:
            logger.error(f"General chat failed: {e}")
            return "抱歉，聊天服务暂时不可用", []
    
    def _extract_generation_target(self, text: str) -> str:
        """提取生成目标"""
        # 移除指令词
        target = text
        for word in ["生成", "写", "创建", "帮我", "请"]:
            target = target.replace(word, "").strip()
        
        return target or "投标内容"
    
    async def compress_context(
        self,
        conversation_id: str,
        max_tokens: int = 2000
    ) -> str:
        """压缩上下文（用于长对话）"""
        
        history = self._get_message_history(conversation_id)
        
        if not history:
            return ""
        
        # 简单实现：生成摘要
        if len(history) < 5:
            return ""
        
        summary_text = f"对话已进行{len(history)}轮，涉及以下内容：\n"
        
        for msg in history[-10:]:
            if msg.role == "user":
                summary_text += f"- 用户: {msg.content[:50]}...\n"
        
        # 更新上下文摘要
        if conversation_id in self._contexts:
            self._contexts[conversation_id].summary = summary_text
        
        return summary_text
    
    def get_context(self, conversation_id: str) -> Optional[ChatContext]:
        """获取对话上下文"""
        return self._contexts.get(conversation_id)
    
    def clear_context(self, conversation_id: str):
        """清除对话上下文"""
        if conversation_id in self._contexts:
            del self._contexts[conversation_id]
        if conversation_id in self._message_cache:
            del self._message_cache[conversation_id]


# 全局实例
_chat_manager: Optional[ChatManager] = None


def get_chat_manager(
    llm_client=None,
    bid_generator=None,
    rag_service=None,
    tender_parser=None
) -> ChatManager:
    """获取对话管理器"""
    global _chat_manager
    
    if _chat_manager is None:
        _chat_manager = ChatManager(
            llm_client=llm_client,
            bid_generator=bid_generator,
            rag_service=rag_service,
            tender_parser=tender_parser
        )
    
    return _chat_manager
