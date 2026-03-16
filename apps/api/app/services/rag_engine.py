"""
RAG 引擎服务
整合向量存储、检索、内容生成功能
支持用户自定义AI配置
"""

import os
from typing import List, Dict, Any, Optional
import logging

from app.core.config import settings, get_ai_config_for_user

logger = logging.getLogger(__name__)

# 全局向量存储实例
_vector_store = None


class RAGService:
    """RAG服务类"""
    
    def __init__(self):
        self.embeddings = None
        self.client = None
        self.collection = None
    
    async def initialize(self):
        """初始化RAG引擎"""
        try:
            # 导入ChromaDB
            import chromadb
            
            # 创建Chroma客户端（持久化存储）
            self.client = chromadb.PersistentClient(
                path=settings.CHROMA_PERSIST_DIRECTORY
            )
            
            # 获取或创建集合
            self.collection = self.client.get_or_create_collection(
                name=settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"}
            )
            
            logger.info("RAG engine initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG engine: {e}")
            raise
    
    def _get_openai_client(self, user_id: Optional[str] = None):
        """获取OpenAI客户端（支持用户自定义配置）"""
        from openai import OpenAI
        
        if user_id:
            config = get_ai_config_for_user(user_id)
        else:
            config = {
                "api_key": settings.AI_API_KEY,
                "base_url": settings.AI_BASE_URL,
                "model": settings.AI_MODEL,
                "temperature": settings.AI_TEMPERATURE,
                "max_tokens": settings.AI_MAX_TOKENS
            }
        
        return OpenAI(
            api_key=config["api_key"],
            base_url=config.get("base_url")
        ), config
    
    async def add_document(
        self,
        doc_id: str,
        content: str,
        metadata: Dict[str, Any]
    ):
        """添加文档到向量库"""
        if not self.collection:
            await self.initialize()
        
        try:
            client, _ = self._get_openai_client()
            
            # 生成嵌入向量
            response = client.embeddings.create(
                model="text-embedding-ada-002",
                input=content
            )
            embedding = response.data[0].embedding
            
            # 添加到集合
            self.collection.add(
                ids=[doc_id],
                embeddings=[embedding],
                documents=[content],
                metadatas=[metadata]
            )
            
            logger.info(f"Document {doc_id} added to vector store")
        except Exception as e:
            logger.error(f"Failed to add document: {e}")
            raise
    
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """相似度搜索"""
        if not self.collection:
            await self.initialize()
        
        try:
            client, _ = self._get_openai_client()
            
            # 生成查询嵌入
            response = client.embeddings.create(
                model="text-embedding-ada-002",
                input=query
            )
            query_embedding = response.data[0].embedding
            
            # 执行搜索
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=filter_metadata
            )
            
            # 格式化结果
            search_results = []
            if results.ids and results.ids[0]:
                for i, doc_id in enumerate(results.ids[0]):
                    search_results.append({
                        "id": doc_id,
                        "content": results.documents[0][i] if results.documents else "",
                        "metadata": results.metadatas[0][i] if results.metadatas else {},
                        "score": 1 - (results.distances[0][i] if results.distances else 1)
                    })
            
            return search_results
        except Exception as e:
            logger.error(f"Failed to search: {e}")
            return []
    
    async def delete_document(self, doc_id: str):
        """删除文档"""
        if not self.collection:
            await self.initialize()
        
        try:
            self.collection.delete(ids=[doc_id])
            logger.info(f"Document {doc_id} deleted from vector store")
        except Exception as e:
            logger.error(f"Failed to delete document: {e}")
            raise
    
    async def generate_content(
        self,
        prompt: str,
        context: str,
        system_prompt: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> str:
        """生成内容（支持用户自定义配置）"""
        try:
            client, config = self._get_openai_client(user_id)
            
            # 构建消息
            messages = []
            
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            else:
                messages.append({
                    "role": "system",
                    "content": "你是一位专业的投标文件编写专家，擅长编写高质量的投标文档。"
                })
            
            messages.append({
                "role": "user",
                "content": f"参考内容：\n{context}\n\n用户请求：\n{prompt}"
            })
            
            # 调用API
            response = client.chat.completions.create(
                model=config.get("model", settings.AI_MODEL),
                messages=messages,
                temperature=config.get("temperature", settings.AI_TEMPERATURE),
                max_tokens=config.get("max_tokens", settings.AI_MAX_TOKENS)
            )
            
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Failed to generate content: {e}")
            raise
    
    async def stream_generate(
        self,
        prompt: str,
        context: str,
        system_prompt: Optional[str] = None,
        user_id: Optional[str] = None
    ):
        """流式生成内容（支持用户自定义配置）"""
        try:
            client, config = self._get_openai_client(user_id)
            
            # 构建消息
            messages = []
            
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            else:
                messages.append({
                    "role": "system",
                    "content": "你是一位专业的投标文件编写专家，擅长编写高质量的投标文档。"
                })
            
            messages.append({
                "role": "user",
                "content": f"参考内容：\n{context}\n\n用户请求：\n{prompt}"
            })
            
            # 流式调用API
            response = client.chat.completions.create(
                model=config.get("model", settings.AI_MODEL),
                messages=messages,
                temperature=config.get("temperature", settings.AI_TEMPERATURE),
                max_tokens=config.get("max_tokens", settings.AI_MAX_TOKENS),
                stream=True
            )
            
            for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"Failed to stream generate: {e}")
            raise


# 全局RAG服务实例
rag_service = RAGService()


async def init_vector_store():
    """初始化向量存储"""
    global _vector_store
    await rag_service.initialize()
    _vector_store = rag_service


def get_rag_service() -> RAGService:
    """获取RAG服务"""
    return rag_service
