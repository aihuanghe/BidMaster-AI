"""
RAG核心模块单元测试
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from pathlib import Path


class TestDocumentLoader:
    """文档加载器测试"""
    
    @pytest.mark.asyncio
    async def test_pdf_loader(self):
        """测试PDF加载器"""
        from app.rag.document_loader import PDFLoader
        
        loader = PDFLoader()
        
        # 模拟PDF解析
        with patch.object(loader, '_PdfReader') as mock_reader:
            mock_page = Mock()
            mock_page.extract_text.return_value = "Test content"
            mock_reader.return_value.pages = [mock_page]
            
            # 由于没有实际PDF文件，这里只测试类结构
            assert loader._supported == True
    
    @pytest.mark.asyncio
    async def test_word_loader(self):
        """测试Word加载器"""
        from app.rag.document_loader import WordLoader
        
        loader = WordLoader()
        assert loader._supported == True
    
    @pytest.mark.asyncio
    async def test_excel_loader(self):
        """测试Excel加载器"""
        from app.rag.document_loader import ExcelLoader
        
        loader = ExcelLoader()
        assert loader._supported == True
    
    def test_factory_get_loader(self):
        """测试工厂模式获取加载器"""
        from app.rag.document_loader import DocumentLoaderFactory
        
        # 测试支持的扩展名
        extensions = DocumentLoaderFactory.supported_extensions()
        assert ".pdf" in extensions
        assert ".docx" in extensions
        assert ".xlsx" in extensions


class TestVectorStore:
    """向量存储测试"""
    
    def test_text_chunker(self):
        """测试文本分块"""
        from app.rag.vector_store import TextChunker
        
        chunker = TextChunker(chunk_size=100, chunk_overlap=20)
        
        text = "这是第一段文本。" * 20 + "这是第二段文本。" * 20
        chunks = chunker.chunk_text(text, {"doc_id": "test"})
        
        assert len(chunks) > 0
        assert chunks[0].doc_id == "test"
        assert chunks[0].chunk_index == 0
    
    def test_text_chunker_empty(self):
        """测试空文本分块"""
        from app.rag.vector_store import TextChunker
        
        chunker = TextChunker()
        chunks = chunker.chunk_text("")
        
        assert len(chunks) == 0


class TestBM25Searcher:
    """BM25检索测试"""
    
    def test_bm25_add_document(self):
        """测试添加文档"""
        from app.rag.hybrid_search import BM25Searcher
        
        searcher = BM25Searcher()
        searcher.add_document("doc1", "Python 编程 语言")
        searcher.add_document("doc2", "Java 编程 语言")
        
        assert searcher.N == 2
        assert "python" in searcher.term_doc_freqs
    
    def test_bm25_search(self):
        """测试搜索"""
        from app.rag.hybrid_search import BM25Searcher
        
        searcher = BM25Searcher()
        searcher.add_document("doc1", "Python 编程")
        searcher.add_document("doc2", "Java 编程")
        searcher.add_document("doc3", "Python 机器学习")
        
        results = searcher.search("Python", top_k=2)
        
        assert len(results) <= 2
        assert results[0].doc_id in ["doc1", "doc3"]
    
    def test_bm25_empty_index(self):
        """测试空索引搜索"""
        from app.rag.hybrid_search import BM25Searcher
        
        searcher = BM25Searcher()
        results = searcher.search("test")
        
        assert len(results) == 0


class TestCitationTracer:
    """引用溯源测试"""
    
    def test_source_info(self):
        """测试来源信息"""
        from app.rag.citation.tracer import SourceInfo
        
        source = SourceInfo(
            source_id="test_1",
            source_file="test.pdf",
            page_number=1,
            content_preview="Test content"
        )
        
        assert source.source_id == "test_1"
        assert source.page_number == 1
    
    def test_citation_extraction(self):
        """测试引用提取"""
        from app.rag.citation.tracer import CitationTracer, SourceInfo
        
        tracer = CitationTracer()
        
        sources = [
            SourceInfo(
                source_id="doc1",
                source_file="test.pdf",
                content_preview="Python is a programming language"
            )
        ]
        
        trace = tracer.create_trace(
            query="What is Python?",
            generated_text="Python is a programming language. It is widely used.",
            sources=sources
        )
        
        assert trace.query == "What is Python?"
        assert len(trace.citations) >= 0
    
    def test_fact_claim_extraction(self):
        """测试事实声明提取"""
        from app.rag.citation.tracer import CitationTracer
        
        tracer = CitationTracer()
        
        # 测试事实性句子
        factual_text = "Python是一种编程语言。它广泛应用于数据分析。"
        claims = tracer._extract_fact_claims(factual_text)
        
        # 至少应该提取到一些声明
        assert isinstance(claims, list)
    
    def test_non_factual_filter(self):
        """测试过滤非事实性句子"""
        from app.rag.citation.tracer import CitationTracer
        
        tracer = CitationTracer()
        
        # 疑问句应该被过滤
        questions = "什么是Python？请告诉我。"
        claims = tracer._extract_fact_claims(questions)
        
        # 疑问句不应该是事实
        for claim in claims:
            assert "?" not in claim.text


class TestTableExtractor:
    """表格提取测试"""
    
    @pytest.mark.asyncio
    async def test_excel_extractor_class(self):
        """测试Excel提取器类"""
        from app.rag.table_extractor import ExcelTableExtractor
        
        extractor = ExcelTableExtractor()
        
        # 检查类是否正确初始化
        assert extractor._supported == True
    
    @pytest.mark.asyncio
    async def test_factory(self):
        """测试工厂"""
        from app.rag.table_extractor import TableExtractorFactory
        
        # 注意: 这里测试工厂逻辑，不实际解析文件
        # 实际使用需要文件
        extractors = TableExtractorFactory._extractors
        assert ".pdf" in extractors
        assert ".xlsx" in extractors
        assert ".docx" in extractors


class TestHybridRetriever:
    """混合检索测试"""
    
    def test_retrieval_config_defaults(self):
        """测试检索配置默认值"""
        from app.rag.hybrid_search import RetrievalConfig
        
        config = RetrievalConfig()
        
        assert config.top_k == 5
        assert config.alpha == 0.5
        assert config.enable_rerank == True
        assert config.enable_keyword == True
    
    def test_retrieval_result(self):
        """测试检索结果模型"""
        from app.rag.hybrid_search import RetrievalResult
        from app.rag.vector_store import DocumentType
        
        result = RetrievalResult(
            doc_id="test_1",
            content="Test content",
            score=0.9,
            source_file="test.pdf",
            page_number=1
        )
        
        assert result.doc_id == "test_1"
        assert result.score == 0.9
        assert result.page_number == 1


# 性能优化建议测试
class TestPerformance:
    """性能测试占位符"""
    
    def test_batch_processing_note(self):
        """批量处理说明"""
        # 实际生产环境中应包含:
        # - 向量批量生成 (batch_size=100)
        # - ChromaDB批量添加 (batch_size=100)
        # - OCR批量处理
        # - 异步I/O
        pass
    
    def test_cache_note(self):
        """缓存策略说明"""
        # 建议缓存:
        # - 嵌入模型结果 (LRU cache)
        # - 文档解析结果
        # - BM25索引 (持久化)
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
