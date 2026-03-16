"""
向量化与存储模块
支持多种嵌入模型和向量存储
"""

import os
import logging
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

import numpy as np
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class EmbeddingModelType(str, Enum):
    """嵌入模型类型"""
    OPENAI = "openai"
    BGE = "bge"
    M3E = "m3e"
    LOCAL = "local"


class DocumentType(str, Enum):
    """文档类型"""
    TEXT = "text"
    TABLE = "table"
    IMAGE = "image"
    MIXED = "mixed"


class EmbeddingResult(BaseModel):
    """嵌入结果"""
    embedding: List[float]
    model: str
    tokens: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IndexedDocument(BaseModel):
    """索引后的文档"""
    doc_id: str
    content: str
    content_type: DocumentType = DocumentType.TEXT
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    chunk_index: int = 0
    source_file: Optional[str] = None
    page_number: Optional[int] = None
    position: Dict[str, Any] = Field(default_factory=dict)


class SearchResult(BaseModel):
    """搜索结果"""
    doc_id: str
    content: str
    score: float
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source_file: Optional[str] = None
    page_number: Optional[int] = None
    content_type: DocumentType = DocumentType.TEXT


class BaseEmbeddingModel:
    """嵌入模型基类"""
    
    def __init__(self, model_name: str, api_key: Optional[str] = None):
        self.model_name = model_name
        self.api_key = api_key
    
    @property
    def dimension(self) -> int:
        """返回向量维度"""
        raise NotImplementedError
    
    async def embed(self, text: Union[str, List[str]]) -> Union[EmbeddingResult, List[EmbeddingResult]]:
        """生成嵌入向量"""
        raise NotImplementedError
    
    async def embed_documents(self, texts: List[str]) -> List[EmbeddingResult]:
        """批量生成嵌入向量"""
        raise NotImplementedError


class OpenAIEmbeddingModel(BaseEmbeddingModel):
    """OpenAI嵌入模型"""
    
    def __init__(self, model_name: str = "text-embedding-ada-002", api_key: Optional[str] = None, base_url: Optional[str] = None):
        super().__init__(model_name, api_key)
        self.base_url = base_url
        self._client = None
    
    @property
    def dimension(self) -> int:
        if "ada-002" in self.model_name:
            return 1536
        elif "v3" in self.model_name:
            return 3072
        return 1536
    
    def _get_client(self):
        """获取OpenAI客户端"""
        if self._client is None:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(
                api_key=self.api_key or os.getenv("OPENAI_API_KEY"),
                base_url=self.base_url
            )
        return self._client
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def embed(self, text: Union[str, List[str]]) -> Union[EmbeddingResult, List[EmbeddingResult]]:
        """生成嵌入向量"""
        client = self._get_client()
        
        if isinstance(text, str):
            texts = [text]
            single = True
        else:
            texts = text
            single = False
        
        try:
            response = await client.embeddings.create(
                model=self.model_name,
                input=texts
            )
            
            results = [
                EmbeddingResult(
                    embedding=item.embedding,
                    model=self.model_name,
                    tokens=item.embedding.usage.total_tokens if hasattr(item.embedding, 'usage') else None
                )
                for item in response.data
            ]
            
            return results[0] if single else results
            
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
    
    async def embed_documents(self, texts: List[str]) -> List[EmbeddingResult]:
        """批量生成嵌入向量"""
        return await self.embed(texts)


class BGEEmbeddingModel(BaseEmbeddingModel):
    """BGE嵌入模型（支持本地部署）"""
    
    def __init__(self, model_name: str = "bge-large-zh-v1.5", api_key: Optional[str] = None, base_url: Optional[str] = None):
        super().__init__(model_name, api_key)
        self.base_url = base_url
        self._model = None
    
    @property
    def dimension(self) -> int:
        return 1024  # bge-large
    
    def _get_model(self):
        """获取本地模型"""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
            except ImportError:
                raise ImportError("sentence-transformers not installed")
        return self._model
    
    async def embed(self, text: Union[str, List[str]]) -> Union[EmbeddingResult, List[EmbeddingResult]]:
        """生成嵌入向量"""
        model = self._get_model()
        
        if isinstance(text, str):
            texts = [text]
            single = True
        else:
            texts = text
            single = False
        
        try:
            embeddings = model.encode(texts, convert_to_numpy=True)
            
            results = [
                EmbeddingResult(
                    embedding=emb.tolist(),
                    model=self.model_name
                )
                for emb in embeddings
            ]
            
            return results[0] if single else results
            
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
    
    async def embed_documents(self, texts: List[str]) -> List[EmbeddingResult]:
        """批量生成嵌入向量"""
        return await self.embed(texts)


class EmbeddingModelFactory:
    """嵌入模型工厂"""
    
    _models = {
        EmbeddingModelType.OPENAI: OpenAIEmbeddingModel,
        EmbeddingModelType.BGE: BGEEmbeddingModel,
    }
    
    @classmethod
    def create(
        cls,
        model_type: EmbeddingModelType = EmbeddingModelType.OPENAI,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None
    ) -> BaseEmbeddingModel:
        """创建嵌入模型"""
        model_class = cls._models.get(model_type)
        if not model_class:
            raise ValueError(f"Unknown model type: {model_type}")
        
        if model_name is None:
            if model_type == EmbeddingModelType.OPENAI:
                model_name = "text-embedding-ada-002"
            elif model_type == EmbeddingModelType.BGE:
                model_name = "bge-large-zh-v1.5"
        
        return model_class(model_name=model_name, api_key=api_key, base_url=base_url)


class ChromaVectorStore:
    """Chroma向量存储"""
    
    def __init__(
        self,
        persist_directory: str = "./chroma_data",
        collection_name: str = "bidmaster_knowledge",
        embedding_model: Optional[BaseEmbeddingModel] = None
    ):
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self._client = None
        self._collection = None
    
    def _get_client(self):
        """获取Chroma客户端"""
        if self._client is None:
            import chromadb
            from chromadb.config import Settings
            
            self._client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )
        return self._client
    
    def _get_collection(self):
        """获取或创建集合"""
        if self._collection is None:
            client = self._get_client()
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
        return self._collection
    
    async def initialize(self):
        """初始化向量存储"""
        try:
            self._get_collection()
            logger.info(f"Chroma store initialized: {self.collection_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Chroma store: {e}")
            raise
    
    async def add_documents(
        self,
        documents: List[IndexedDocument],
        batch_size: int = 100
    ):
        """添加文档到向量库"""
        if not self._collection:
            await self.initialize()
        
        if not self.embedding_model:
            raise ValueError("Embedding model not set")
        
        try:
            # 分批处理
            for i in range(0, len(documents), batch_size):
                batch = documents[i:i + batch_size]
                
                # 批量生成嵌入
                texts = [doc.content for doc in batch]
                embeddings_results = await self.embedding_model.embed_documents(texts)
                
                ids = []
                embeddings = []
                docs = []
                metadatas = []
                
                for doc, emb_result in zip(batch, embeddings_results):
                    doc_id = f"{doc.doc_id}_chunk_{doc.chunk_index}"
                    ids.append(doc_id)
                    embeddings.append(emb_result.embedding)
                    docs.append(doc.content)
                    
                    # 构建元数据
                    metadata = {
                        **doc.metadata,
                        "doc_id": doc.doc_id,
                        "content_type": doc.content_type,
                        "source_file": doc.source_file or "",
                        "page_number": doc.page_number or -1,
                        "chunk_index": doc.chunk_index,
                        "indexed_at": datetime.utcnow().isoformat()
                    }
                    metadatas.append(metadata)
                
                self._collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    documents=docs,
                    metadatas=metadatas
                )
                
                logger.info(f"Indexed {len(batch)} documents (batch {i // batch_size + 1})")
            
        except Exception as e:
            logger.error(f"Failed to add documents: {e}")
            raise
    
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
        content_type: Optional[DocumentType] = None
    ) -> List[SearchResult]:
        """向量相似度搜索"""
        if not self._collection:
            await self.initialize()
        
        if not self.embedding_model:
            raise ValueError("Embedding model not set")
        
        try:
            # 生成查询嵌入
            query_embedding = await self.embedding_model.embed(query)
            
            # 构建过滤条件
            where = filter_metadata or {}
            if content_type:
                where["content_type"] = content_type
            
            # 执行搜索
            results = self._collection.query(
                query_embeddings=[query_embedding.embedding],
                n_results=top_k,
                where=where if where else None,
                include=["documents", "metadatas", "distances"]
            )
            
            search_results = []
            if results.ids and results.ids[0]:
                for i, doc_id in enumerate(results.ids[0]):
                    metadata = results.metadatas[0][i] if results.metadatas else {}
                    
                    search_results.append(SearchResult(
                        doc_id=metadata.get("doc_id", doc_id),
                        content=results.documents[0][i] if results.documents else "",
                        score=1 - (results.distances[0][i] if results.distances else 1),
                        metadata=metadata,
                        source_file=metadata.get("source_file"),
                        page_number=metadata.get("page_number") if metadata.get("page_number", -1) > 0 else None,
                        content_type=DocumentType(metadata.get("content_type", "text"))
                    ))
            
            return search_results
            
        except Exception as e:
            logger.error(f"Failed to search: {e}")
            return []
    
    async def delete_documents(self, doc_ids: List[str]):
        """删除文档"""
        if not self._collection:
            await self.initialize()
        
        try:
            # 删除所有相关的chunks
            ids_to_delete = []
            for doc_id in doc_ids:
                # 获取该文档的所有chunks
                results = self._collection.get(
                    where={"doc_id": doc_id},
                    include=["ids"]
                )
                if results.ids:
                    ids_to_delete.extend(results.ids)
            
            if ids_to_delete:
                self._collection.delete(ids=ids_to_delete)
            
            logger.info(f"Deleted {len(ids_to_delete)} document chunks")
            
        except Exception as e:
            logger.error(f"Failed to delete documents: {e}")
            raise
    
    async def get_document_chunks(self, doc_id: str) -> List[SearchResult]:
        """获取文档的所有chunks"""
        if not self._collection:
            await self.initialize()
        
        try:
            results = self._collection.get(
                where={"doc_id": doc_id},
                include=["documents", "metadatas", "distances"]
            )
            
            chunks = []
            if results.ids:
                for i, chunk_id in enumerate(results.ids):
                    metadata = results.metadatas[i] if results.metadatas else {}
                    
                    chunks.append(SearchResult(
                        doc_id=doc_id,
                        content=results.documents[i] if results.documents else "",
                        score=1 - (results.distances[i] if results.distances else 1),
                        metadata=metadata,
                        source_file=metadata.get("source_file"),
                        page_number=metadata.get("page_number") if metadata.get("page_number", -1) > 0 else None,
                        content_type=DocumentType(metadata.get("content_type", "text"))
                    ))
            
            return chunks
            
        except Exception as e:
            logger.error(f"Failed to get document chunks: {e}")
            return []
    
    async def count(self) -> int:
        """获取文档总数"""
        if not self._collection:
            await self.initialize()
        return self._collection.count()


class TextChunker:
    """文本分块器"""
    
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        separators: List[str] = None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", "。", "！", "？", ".", "!", "?", ";", ";"]
    
    def chunk_text(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> List[IndexedDocument]:
        """将文本分块"""
        if not text:
            return []
        
        chunks = []
        metadata = metadata or {}
        
        # 简单的重叠分块
        start = 0
        chunk_index = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            # 尝试在分隔符处断开
            if end < len(text):
                for sep in self.separators:
                    last_sep = text.rfind(sep, start, end)
                    if last_sep > start:
                        end = last_sep + len(sep)
                        break
            
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                chunks.append(IndexedDocument(
                    doc_id=metadata.get("doc_id", ""),
                    content=chunk_text,
                    metadata=metadata,
                    chunk_index=chunk_index,
                    source_file=metadata.get("source_file"),
                    page_number=metadata.get("page_number")
                ))
                chunk_index += 1
            
            start = end - self.chunk_overlap
            if start < 0:
                start = 0
        
        return chunks


# 全局实例
_embedding_model = None
_vector_store = None
_text_chunker = None


def get_embedding_model(
    model_type: EmbeddingModelType = EmbeddingModelType.OPENAI,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None
) -> BaseEmbeddingModel:
    """获取嵌入模型"""
    global _embedding_model
    
    if _embedding_model is None:
        _embedding_model = EmbeddingModelFactory.create(
            model_type=model_type,
            model_name=model_name,
            api_key=api_key,
            base_url=base_url
        )
    
    return _embedding_model


def get_vector_store(
    persist_directory: str = "./chroma_data",
    collection_name: str = "bidmaster_knowledge",
    embedding_model: Optional[BaseEmbeddingModel] = None
) -> ChromaVectorStore:
    """获取向量存储"""
    global _vector_store
    
    if _vector_store is None:
        _vector_store = ChromaVectorStore(
            persist_directory=persist_directory,
            collection_name=collection_name,
            embedding_model=embedding_model or get_embedding_model()
        )
    
    return _vector_store


def get_text_chunker(
    chunk_size: int = 500,
    chunk_overlap: int = 50
) -> TextChunker:
    """获取文本分块器"""
    global _text_chunker
    
    if _text_chunker is None:
        _text_chunker = TextChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
    
    return _text_chunker
