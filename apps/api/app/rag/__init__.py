"""
RAG核心模块
"""

from app.rag.document_loader import (
    DocumentLoaderFactory,
    PDFLoader,
    WordLoader,
    ExcelLoader,
    ImageLoader,
    parse_document,
    get_supported_extensions,
    ParsedDocument,
    DocumentMetadata,
    TableData,
    ImageData,
    DocumentChunk
)

from app.rag.vector_store import (
    ChromaVectorStore,
    OpenAIEmbeddingModel,
    BGEEmbeddingModel,
    EmbeddingModelFactory,
    TextChunker,
    get_embedding_model,
    get_vector_store,
    get_text_chunker,
    IndexedDocument,
    SearchResult,
    DocumentType,
    EmbeddingModelType
)

from app.rag.hybrid_search import (
    HybridRetriever,
    BM25Searcher,
    CrossEncoderReranker,
    RetrievalConfig,
    RetrievalResult,
    get_hybrid_retriever
)

from app.rag.citation.tracer import (
    CitationTracer,
    SourceLinker,
    CitationFormatter,
    SourceInfo,
    Citation,
    CitationTrace,
    get_citation_tracer,
    create_citation_trace
)

__all__ = [
    # Document Loader
    "DocumentLoaderFactory",
    "PDFLoader", 
    "WordLoader",
    "ExcelLoader",
    "ImageLoader",
    "parse_document",
    "get_supported_extensions",
    "ParsedDocument",
    "DocumentMetadata",
    "TableData",
    "ImageData",
    "DocumentChunk",
    
    # Vector Store
    "ChromaVectorStore",
    "OpenAIEmbeddingModel",
    "BGEEmbeddingModel",
    "EmbeddingModelFactory",
    "TextChunker",
    "get_embedding_model",
    "get_vector_store",
    "get_text_chunker",
    "IndexedDocument",
    "SearchResult",
    "DocumentType",
    "EmbeddingModelType",
    
    # Hybrid Search
    "HybridRetriever",
    "BM25Searcher",
    "CrossEncoderReranker",
    "RetrievalConfig",
    "RetrievalResult",
    "get_hybrid_retriever",
    
    # Citation
    "CitationTracer",
    "SourceLinker", 
    "CitationFormatter",
    "SourceInfo",
    "Citation",
    "CitationTrace",
    "get_citation_tracer",
    "create_citation_trace"
]
