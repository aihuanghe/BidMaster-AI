"""
混合检索引擎
整合向量检索、关键词检索和重排序
"""

import os
import logging
import json
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict

from pydantic import BaseModel, Field

from app.rag.vector_store import (
    ChromaVectorStore,
    BaseEmbeddingModel,
    SearchResult,
    IndexedDocument,
    get_vector_store,
    DocumentType
)
from app.rag.document_loader import ParsedDocument, DocumentChunk

logger = logging.getLogger(__name__)


class RetrievalResult(BaseModel):
    """检索结果"""
    doc_id: str
    content: str
    score: float
    rerank_score: Optional[float] = None
    content_type: DocumentType = DocumentType.TEXT
    source_file: Optional[str] = None
    page_number: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    citations: List[str] = field(default_factory=list)


class BM25Result(BaseModel):
    """BM25检索结果"""
    doc_id: str
    content: str
    score: float
    source_file: Optional[str] = None
    page_number: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RetrievalConfig(BaseModel):
    """检索配置"""
    top_k: int = 5
    dense_top_k: int = 20  # 向量检索候选数
    sparse_top_k: int = 20  # 关键词检索候选数
    rerank_top_k: int = 5  # 重排序后返回数
    alpha: float = 0.5  # 混合检索权重 (0=关键词, 1=向量)
    enable_rerank: bool = True
    enable_keyword: bool = True
    min_score: float = 0.3  # 最小相似度阈值
    content_types: Optional[List[DocumentType]] = None
    date_filter: Optional[Dict[str, str]] = None  # {"start": "2023-01-01", "end": "2024-12-31"}
    custom_filters: Dict[str, Any] = Field(default_factory=dict)


class BM25Searcher:
    """BM25关键词检索"""
    
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.documents: Dict[str, str] = {}
        self.doc_metadata: Dict[str, Dict[str, Any]] = {}
        self.avgdl = 0
        self.doc_lengths: Dict[str, int] = {}
        self.term_doc_freqs: Dict[str, Dict[str, int]] = {}
        self.doc_freqs: Dict[str, int] = {}
        self.N = 0
    
    def add_document(self, doc_id: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        """添加文档"""
        self.documents[doc_id] = content
        self.doc_metadata[doc_id] = metadata or {}
        self.doc_lengths[doc_id] = len(content)
        
        # 词频统计
        terms = self._tokenize(content)
        term_freqs: Dict[str, int] = defaultdict(int)
        
        for term in terms:
            term_freqs[term] += 1
            if term not in self.term_doc_freqs:
                self.term_doc_freqs[term] = {}
            self.term_doc_freqs[term][doc_id] = term_freqs[term]
        
        # 文档频率
        for term in set(terms):
            self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1
        
        self.N += 1
    
    def _tokenize(self, text: str) -> List[str]:
        """分词"""
        import re
        text = text.lower()
        tokens = re.findall(r'\w+', text, re.UNICODE)
        return tokens
    
    def _calculate_idf(self, term: str) -> float:
        """计算IDF"""
        df = self.doc_freqs.get(term, 0)
        if df == 0:
            return 0
        return (self.N - df + 0.5) / (df + 0.5)
    
    def _calculate_score(self, doc_id: str, query_terms: List[str]) -> float:
        """计算BM25分数"""
        if doc_id not in self.documents:
            return 0
        
        doc_length = self.doc_lengths[doc_id]
        if self.avgdl == 0:
            return 0
        
        score = 0
        terms = self._tokenize(self.documents[doc_id])
        
        for term in query_terms:
            if term not in self.term_doc_freqs:
                continue
            
            tf = self.term_doc_freqs[term].get(doc_id, 0)
            idf = self._calculate_idf(term)
            
            numerator = tf * (self.k1 + 1)
            denominator = tf + self.k1 * (1 - self.b + self.b * doc_length / self.avgdl)
            
            score += idf * numerator / denominator
        
        return score
    
    def search(self, query: str, top_k: int = 10) -> List[BM25Result]:
        """搜索"""
        # 更新平均文档长度
        self.avgdl = sum(self.doc_lengths.values()) / max(self.N, 1)
        
        query_terms = self._tokenize(query)
        
        scores = []
        for doc_id in self.documents:
            score = self._calculate_score(doc_id, query_terms)
            if score > 0:
                scores.append((doc_id, score))
        
        # 排序
        scores.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for doc_id, score in scores[:top_k]:
            results.append(BM25Result(
                doc_id=doc_id,
                content=self.documents[doc_id],
                score=score,
                source_file=self.doc_metadata.get(doc_id, {}).get("source_file"),
                page_number=self.doc_metadata.get(doc_id, {}).get("page_number"),
                metadata=self.doc_metadata.get(doc_id, {})
            ))
        
        return results
    
    def reset(self):
        """重置索引"""
        self.documents = {}
        self.doc_metadata = {}
        self.doc_lengths = {}
        self.term_doc_freqs = {}
        self.doc_freqs = {}
        self.N = 0
        self.avgdl = 0


class CrossEncoderReranker:
    """Cross-Encoder重排序模型"""
    
    def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
        self.model_name = model_name
        self._model = None
    
    def _get_model(self):
        """获取模型"""
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(self.model_name)
            except ImportError:
                logger.warning("sentence-transformers not installed, reranking disabled")
                return None
        return self._model
    
    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5
    ) -> List[RetrievalResult]:
        """重排序"""
        model = self._get_model()
        if model is None:
            return candidates[:top_k]
        
        try:
            # 构建查询-文档对
            pairs = [(query, candidate.content) for candidate in candidates]
            
            # 批量预测
            scores = model.predict(pairs)
            
            # 添加rerank分数
            for candidate, score in zip(candidates, scores):
                candidate.rerank_score = float(score)
            
            # 按rerank分数排序
            candidates.sort(key=lambda x: x.rerank_score or x.score, reverse=True)
            
            return candidates[:top_k]
            
        except Exception as e:
            logger.error(f"Reranking failed: {e}")
            return candidates[:top_k]


class HybridRetriever:
    """混合检索引擎"""
    
    def __init__(
        self,
        vector_store: Optional[ChromaVectorStore] = None,
        embedding_model: Optional[BaseEmbeddingModel] = None
    ):
        self.vector_store = vector_store or get_vector_store()
        self.bm25_searcher = BM25Searcher()
        self.reranker = CrossEncoderReranker()
        self._indexed_documents: Dict[str, Dict[str, Any]] = {}
    
    async def initialize(self):
        """初始化"""
        await self.vector_store.initialize()
        await self._build_bm25_index()
        logger.info("Hybrid retriever initialized")
    
    async def _build_bm25_index(self):
        """构建BM25索引"""
        try:
            # 从向量存储中获取所有文档来构建BM25索引
            # 注意: 这需要遍历所有文档，生产环境可能需要单独存储
            pass
        except Exception as e:
            logger.warning(f"Failed to build BM25 index: {e}")
    
    def add_documents(self, documents: List[IndexedDocument]):
        """添加文档到索引"""
        for doc in documents:
            doc_key = f"{doc.doc_id}_chunk_{doc.chunk_index}"
            self._indexed_documents[doc_key] = {
                "content": doc.content,
                "doc_id": doc.doc_id,
                "metadata": doc.metadata,
                "source_file": doc.source_file,
                "page_number": doc.page_number,
                "content_type": doc.content_type
            }
            
            # 添加到BM25索引
            self.bm25_searcher.add_document(
                doc_id=doc_key,
                content=doc.content,
                metadata={
                    "doc_id": doc.doc_id,
                    "source_file": doc.source_file,
                    "page_number": doc.page_number,
                    "content_type": doc.content_type
                }
            )
    
    async def dense_search(
        self,
        query: str,
        top_k: int = 20,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[RetrievalResult]:
        """向量相似度检索"""
        try:
            results = await self.vector_store.search(
                query=query,
                top_k=top_k,
                filter_metadata=filter_metadata
            )
            
            return [
                RetrievalResult(
                    doc_id=r.doc_id,
                    content=r.content,
                    score=r.score,
                    content_type=r.content_type,
                    source_file=r.source_file,
                    page_number=r.page_number,
                    metadata=r.metadata
                )
                for r in results
            ]
        except Exception as e:
            logger.error(f"Dense search failed: {e}")
            return []
    
    def sparse_search(
        self,
        query: str,
        top_k: int = 20,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[RetrievalResult]:
        """关键词BM25检索"""
        try:
            results = self.bm25_searcher.search(query, top_k)
            
            # 应用过滤
            if filter_metadata:
                results = self._apply_filters(results, filter_metadata)
            
            # 归一化分数
            max_score = max(r.score for r in results) if results else 1
            
            return [
                RetrievalResult(
                    doc_id=r.doc_id,
                    content=r.content,
                    score=r.score / max_score if max_score > 0 else 0,
                    source_file=r.source_file,
                    page_number=r.page_number,
                    metadata=r.metadata
                )
                for r in results
            ]
        except Exception as e:
            logger.error(f"Sparse search failed: {e}")
            return []
    
    def _apply_filters(
        self,
        results: List[BM25Result],
        filters: Dict[str, Any]
    ) -> List[BM25Result]:
        """应用过滤条件"""
        filtered = []
        
        for result in results:
            metadata = result.metadata or {}
            match = True
            
            for key, value in filters.items():
                if key == "source_file" and metadata.get("source_file") != value:
                    match = False
                elif key == "content_type" and metadata.get("content_type") != value:
                    match = False
                elif key in metadata and metadata[key] != value:
                    match = False
            
            if match:
                filtered.append(result)
        
        return filtered
    
    def _fuse_scores(
        self,
        dense_results: List[RetrievalResult],
        sparse_results: List[RetrievalResult],
        alpha: float = 0.5
    ) -> List[RetrievalResult]:
        """融合向量和关键词检索结果"""
        # 创建结果映射
        doc_scores: Dict[str, Dict[str, Any]] = {}
        
        # 添加向量检索结果
        for result in dense_results:
            if result.doc_id not in doc_scores:
                doc_scores[result.doc_id] = {
                    "content": result.content,
                    "dense_score": 0,
                    "sparse_score": 0,
                    "metadata": result.metadata,
                    "source_file": result.source_file,
                    "page_number": result.page_number
                }
            doc_scores[result.doc_id]["dense_score"] = result.score
        
        # 添加关键词检索结果
        for result in sparse_results:
            if result.doc_id not in doc_scores:
                doc_scores[result.doc_id] = {
                    "content": result.content,
                    "dense_score": 0,
                    "sparse_score": 0,
                    "metadata": result.metadata,
                    "source_file": result.source_file,
                    "page_number": result.page_number
                }
            doc_scores[result.doc_id]["sparse_score"] = result.score
        
        # 计算融合分数
        fused_results = []
        for doc_id, scores in doc_scores.items():
            # RRF (Reciprocal Rank Fusion)
            dense_rrf = 1 / (scores["dense_score"] + 1) if scores["dense_score"] > 0 else 0
            sparse_rrf = 1 / (scores["sparse_score"] + 1) if scores["sparse_score"] > 0 else 0
            
            # 加权融合
            fused_score = alpha * scores["dense_score"] + (1 - alpha) * scores["sparse_score"]
            
            fused_results.append(RetrievalResult(
                doc_id=doc_id,
                content=scores["content"],
                score=fused_score,
                metadata=scores["metadata"],
                source_file=scores["source_file"],
                page_number=scores["page_number"]
            ))
        
        # 排序
        fused_results.sort(key=lambda x: x.score, reverse=True)
        
        return fused_results
    
    async def retrieve(
        self,
        query: str,
        config: Optional[RetrievalConfig] = None
    ) -> List[RetrievalResult]:
        """混合检索主方法"""
        config = config or RetrievalConfig()
        
        filter_metadata = config.custom_filters.copy()
        
        # 日期过滤
        if config.date_filter:
            # 添加到过滤条件
            pass
        
        # 内容类型过滤
        if config.content_types:
            filter_metadata["content_type"] = [ct.value for ct in config.content_types]
        
        dense_results = []
        sparse_results = []
        
        # 向量检索
        if True:  # 始终启用
            dense_results = await self.dense_search(
                query=query,
                top_k=config.dense_top_k,
                filter_metadata=filter_metadata
            )
        
        # 关键词检索
        if config.enable_keyword and self.bm25_searcher.N > 0:
            sparse_results = self.sparse_search(
                query=query,
                top_k=config.sparse_top_k,
                filter_metadata=filter_metadata
            )
        
        # 融合结果
        if sparse_results:
            fused_results = self._fuse_scores(
                dense_results,
                sparse_results,
                config.alpha
            )
        else:
            fused_results = dense_results
        
        # 最小分数过滤
        fused_results = [r for r in fused_results if r.score >= config.min_score]
        
        # 重排序
        if config.enable_rerank and fused_results:
            fused_results = self.reranker.rerank(
                query=query,
                candidates=fused_results,
                top_k=config.rerank_top_k
            )
        
        # 添加引用
        for i, result in enumerate(fused_results):
            result.citations = [f"[^{i+1}^]"]
        
        return fused_results[:config.top_k]
    
    async def get_source_content(self, doc_id: str) -> Optional[RetrievalResult]:
        """获取原始文档内容"""
        try:
            chunks = await self.vector_store.get_document_chunks(doc_id)
            
            if chunks:
                # 合并所有chunks
                combined_content = "\n\n".join([c.content for c in chunks])
                
                return RetrievalResult(
                    doc_id=doc_id,
                    content=combined_content,
                    score=1.0,
                    metadata=chunks[0].metadata if chunks else {},
                    source_file=chunks[0].source_file if chunks else None,
                    page_number=chunks[0].page_number if chunks else None
                )
        except Exception as e:
            logger.error(f"Failed to get source content: {e}")
        
        return None


# 全局实例
_hybrid_retriever: Optional[HybridRetriever] = None


def get_hybrid_retriever(
    vector_store: Optional[ChromaVectorStore] = None,
    embedding_model: Optional[BaseEmbeddingModel] = None
) -> HybridRetriever:
    """获取混合检索器"""
    global _hybrid_retriever
    
    if _hybrid_retriever is None:
        _hybrid_retriever = HybridRetriever(
            vector_store=vector_store,
            embedding_model=embedding_model
        )
    
    return _hybrid_retriever
