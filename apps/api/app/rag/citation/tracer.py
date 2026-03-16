"""
引用溯源模块
实现内容生成的引用追踪和来源关联
"""

import logging
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import re

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class CitationType(str, Enum):
    """引用类型"""
    DIRECT = "direct"  # 直接引用
    INDIRECT = "indirect"  # 间接引用
    TABLE = "table"  # 表格数据
    IMAGE = "image"  # 图片内容
    PAGE = "page"  # 页面引用


class SourceInfo(BaseModel):
    """来源信息"""
    source_id: str
    source_file: Optional[str] = None
    page_number: Optional[int] = None
    content_preview: str = ""
    content_type: str = "text"
    url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    """引用"""
    citation_id: str
    citation_type: CitationType = CitationType.DIRECT
    source_info: SourceInfo
    matched_text: str
    confidence: float = 1.0
    position: Dict[str, Any] = Field(default_factory=dict)


class CitationTrace(BaseModel):
    """引用追踪记录"""
    trace_id: str
    query: str
    generated_text: str
    citations: List[Citation] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FactClaim(BaseModel):
    """事实声明"""
    claim_id: str
    text: str
    start_pos: int
    end_pos: int
    sources: List[str] = Field(default_factory=list)  # source_ids
    confidence: float = 1.0
    is_verified: bool = False


class SourceLinker:
    """来源链接器"""
    
    def __init__(self):
        self._sources: Dict[str, SourceInfo] = {}
    
    def add_source(self, source: SourceInfo):
        """添加来源"""
        self._sources[source.source_id] = source
    
    def add_sources(self, sources: List[SourceInfo]):
        """批量添加来源"""
        for source in sources:
            self.add_source(source)
    
    def get_source(self, source_id: str) -> Optional[SourceInfo]:
        """获取来源"""
        return self._sources.get(source_id)
    
    def link_fact_to_source(
        self,
        fact_text: str,
        source_contents: Dict[str, str]
    ) -> List[Citation]:
        """将事实文本链接到来源"""
        citations = []
        
        for source_id, content in source_contents.items():
            source = self._sources.get(source_id)
            if not source:
                continue
            
            # 简单的文本匹配
            if fact_text.lower() in content.lower():
                citations.append(Citation(
                    citation_id=f"{source_id}_{len(citations)}",
                    citation_type=CitationType.DIRECT,
                    source_info=source,
                    matched_text=fact_text,
                    confidence=1.0
                ))
            else:
                # 检查关键词匹配
                keywords = self._extract_keywords(fact_text)
                matched_keywords = [kw for kw in keywords if kw.lower() in content.lower()]
                
                if matched_keywords:
                    confidence = len(matched_keywords) / len(keywords)
                    citations.append(Citation(
                        citation_id=f"{source_id}_{len(citations)}",
                        citation_type=CitationType.INDIRECT,
                        source_info=source,
                        matched_text=fact_text,
                        confidence=confidence
                    ))
        
        return citations
    
    def _extract_keywords(self, text: str) -> List[str]:
        """提取关键词"""
        import re
        # 移除标点，分词
        text = re.sub(r'[^\w\s]', '', text)
        words = text.split()
        # 过滤停用词和短词
        stopwords = {'的', '是', '在', '有', '和', '了', '与', '或', '及', '等', 'the', 'a', 'an', 'is', 'are', 'in', 'on'}
        keywords = [w for w in words if len(w) > 1 and w.lower() not in stopwords]
        return keywords


class CitationTracer:
    """引用追踪器"""
    
    def __init__(self):
        self._traces: Dict[str, CitationTrace] = {}
        self._source_linker = SourceLinker()
    
    def create_trace(
        self,
        query: str,
        generated_text: str,
        sources: List[SourceInfo],
        metadata: Optional[Dict[str, Any]] = None
    ) -> CitationTrace:
        """创建引用追踪"""
        trace_id = f"trace_{datetime.utcnow().timestamp()}"
        
        # 添加来源
        self._source_linker.add_sources(sources)
        
        # 提取事实声明并链接来源
        fact_claims = self._extract_fact_claims(generated_text)
        
        citations = []
        for claim in fact_claims:
            source_contents = {
                s.source_id: s.content_preview 
                for s in sources
            }
            claim_citations = self._source_linker.link_fact_to_source(
                claim.text,
                source_contents
            )
            citations.extend(claim_citations)
        
        trace = CitationTrace(
            trace_id=trace_id,
            query=query,
            generated_text=generated_text,
            citations=citations,
            metadata=metadata or {}
        )
        
        self._traces[trace_id] = trace
        
        return trace
    
    def _extract_fact_claims(self, text: str) -> List[FactClaim]:
        """从生成文本中提取事实声明"""
        claims = []
        
        # 简单的句子分割
        sentences = re.split(r'[。！？\n]', text)
        
        claim_id = 0
        pos = 0
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                pos += 1
                continue
            
            # 检查是否包含事实性陈述
            if self._is_factual(sentence):
                claims.append(FactClaim(
                    claim_id=f"claim_{claim_id}",
                    text=sentence,
                    start_pos=pos,
                    end_pos=pos + len(sentence),
                    confidence=0.8
                ))
                claim_id += 1
            
            pos += len(sentence) + 1
        
        return claims
    
    def _is_factual(self, sentence: str) -> bool:
        """判断句子是否为事实性陈述"""
        factual_indicators = [
            '是', '为', '有', '位于', '包括', '总计', '达到',
            '同比增长', '下降', '增长', '减少', '提供', '支持',
            '基于', '使用', '采用', '通过', '根据', '按照'
        ]
        
        # 排除疑问句和祈使句
        if '？' in sentence or '?' in sentence:
            return False
        if '请' in sentence or '希望' in sentence or '建议' in sentence:
            return False
        
        # 检查是否包含事实指示词
        for indicator in factual_indicators:
            if indicator in sentence:
                return True
        
        return len(sentence) > 10  # 超过10个字符的陈述句
    
    def format_citations(self, text: str, citations: List[Citation]) -> str:
        """格式化带引用的文本"""
        if not citations:
            return text
        
        # 按位置排序
        citations_sorted = sorted(citations, key=lambda x: x.confidence, reverse=True)
        
        # 为每个唯一来源分配编号
        source_to_index: Dict[str, int] = {}
        index = 1
        
        formatted_text = text
        
        # 添加上标引用
        for citation in citations_sorted:
            source_id = citation.source_info.source_id
            if source_id not in source_to_index:
                source_to_index[source_id] = index
                index += 1
            
            citation_num = source_to_index[source_id]
            # 简单替换：在句末添加引用
            # 实际可能需要更复杂的替换逻辑
        
        return formatted_text
    
    def get_trace(self, trace_id: str) -> Optional[CitationTrace]:
        """获取追踪记录"""
        return self._traces.get(trace_id)
    
    def get_all_traces(self) -> List[CitationTrace]:
        """获取所有追踪记录"""
        return list(self._traces.values())
    
    def get_source_by_id(self, source_id: str) -> Optional[SourceInfo]:
        """获取来源信息"""
        return self._source_linker.get_source(source_id)


class CitationFormatter:
    """引用格式化器"""
    
    @staticmethod
    def format_superscript(text: str, citations: List[Citation]) -> str:
        """格式化为上标引用 [1]"""
        source_map: Dict[str, int] = {}
        citation_list = []
        
        for citation in citations:
            source_id = citation.source_info.source_id
            if source_id not in source_map:
                source_map[source_id] = len(source_map) + 1
            
            citation_list.append((source_map[source_id], citation))
        
        # 按来源分组
        by_source: Dict[int, List[Citation]] = {}
        for idx, citation in citation_list:
            if idx not in by_source:
                by_source[idx] = []
            by_source[idx].append(citation)
        
        # 构建引用文本
        citation_parts = []
        for idx in sorted(by_source.keys()):
            citation_parts.append(f"[^{idx}^]")
        
        if citation_parts:
            text = text + " " + ", ".join(citation_parts)
        
        return text
    
    @staticmethod
    def format_inline_citation(text: str, citation: Citation) -> str:
        """格式化为行内引用"""
        source = citation.source_info
        
        if source.page_number:
            return f"{text} (来源: {source.source_file}, 第{source.page_number}页)"
        elif source.source_file:
            return f"{text} (来源: {source.source_file})"
        else:
            return text
    
    @staticmethod
    def format_reference_list(citations: List[Citation]) -> str:
        """格式化为参考文献列表"""
        source_map: Dict[str, SourceInfo] = {}
        
        for citation in citations:
            source_id = citation.source_info.source_id
            if source_id not in source_map:
                source_map[source_id] = citation.source_info
        
        lines = []
        for idx, source in enumerate(source_map.values(), 1):
            if source.page_number:
                line = f"[^{idx}^] {source.source_file}, 第{source.page_number}页"
            elif source.source_file:
                line = f"[^{idx}^] {source.source_file}"
            else:
                line = f"[^{idx}^] {source.source_id}"
            
            if source.content_preview:
                line += f" - {source.content_preview[:100]}..."
            
            lines.append(line)
        
        return "\n".join(lines)


# 全局实例
_citation_tracer: Optional[CitationTracer] = None


def get_citation_tracer() -> CitationTracer:
    """获取引用追踪器"""
    global _citation_tracer
    
    if _citation_tracer is None:
        _citation_tracer = CitationTracer()
    
    return _citation_tracer


def create_citation_trace(
    query: str,
    generated_text: str,
    retrieval_results: List[Any]
) -> CitationTrace:
    """便捷函数：创建引用追踪"""
    tracer = get_citation_tracer()
    
    # 转换检索结果为来源信息
    sources = []
    for result in retrieval_results:
        sources.append(SourceInfo(
            source_id=result.doc_id,
            source_file=result.source_file,
            page_number=result.page_number,
            content_preview=result.content[:200] if result.content else "",
            content_type=result.content_type.value if hasattr(result, 'content_type') else 'text',
            metadata=result.metadata
        ))
    
    return tracer.create_trace(
        query=query,
        generated_text=generated_text,
        sources=sources
    )
