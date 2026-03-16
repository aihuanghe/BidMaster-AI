"""
文档加载与解析模块
支持PDF、Word、Excel、图片等多种格式文档的解析
"""

import os
import io
import logging
import json
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class DocumentMetadata(BaseModel):
    """文档元数据"""
    file_name: str
    file_type: str
    file_size: int
    page_count: Optional[int] = None
    created_at: Optional[str] = None
    modified_at: Optional[str] = None
    author: Optional[str] = None
    title: Optional[str] = None
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class TableData(BaseModel):
    """表格数据"""
    headers: List[str]
    rows: List[List[str]]
    page_number: Optional[int] = None
    table_index: int = 0
    bounding_box: Optional[Dict[str, float]] = None  # x1, y1, x2, y2


class ImageData(BaseModel):
    """图片数据"""
    image_id: str
    page_number: Optional[int] = None
    image_bytes: Optional[bytes] = None
    image_path: Optional[str] = None
    bounding_box: Optional[Dict[str, float]] = None
    ocr_text: Optional[str] = None
    description: Optional[str] = None


class DocumentChunk(BaseModel):
    """文档片段"""
    chunk_id: str
    content: str
    chunk_type: str  # text, table, image, heading
    page_number: Optional[int] = None
    position: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ParsedDocument(BaseModel):
    """解析后的文档"""
    metadata: DocumentMetadata
    text_content: str = ""
    chunks: List[DocumentChunk] = Field(default_factory=list)
    tables: List[TableData] = Field(default_factory=list)
    images: List[ImageData] = Field(default_factory=list)
    raw_data: Dict[str, Any] = Field(default_factory=dict)


class BaseLoader(ABC):
    """文档加载器基类"""
    
    @abstractmethod
    async def parse(self, file_path: str) -> ParsedDocument:
        """解析文档"""
        pass
    
    def _generate_chunk_id(self, prefix: str, index: int, page_num: Optional[int] = None) -> str:
        """生成片段ID"""
        if page_num:
            return f"{prefix}_{page_num}_{index}"
        return f"{prefix}_{index}"


class PDFLoader(BaseLoader):
    """PDF文档加载器"""
    
    def __init__(self):
        self._supported = True
        try:
            from pdfminer.high_level import extract_text, extract_pages
            from pdfminer.layout import LTTextContainer, LTChar, LTAnno, LAParams
            from pypdf import PdfReader
            self._pdfminer_extract_text = extract_text
            self._pdfminer_extract_pages = extract_pages
            self._PdfReader = PdfReader
            self._laparams = LAParams(line_margin=0.5, word_margin=0.1, char_margin=2.0)
        except ImportError:
            logger.warning("PDF libraries not available")
            self._supported = False
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """解析PDF文档"""
        if not self._supported:
            raise ImportError("PDF libraries not installed")
        
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        metadata = DocumentMetadata(
            file_name=file_path.name,
            file_type="pdf",
            file_size=file_path.stat().st_size,
            created_at=datetime.fromtimestamp(file_path.stat().st_ctime).isoformat(),
            modified_at=datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
        )
        
        chunks = []
        tables = []
        
        try:
            reader = self._PdfReader(str(file_path))
            metadata.page_count = len(reader.pages)
            
            text_content = []
            for page_num, page in enumerate(reader.pages, 1):
                # 提取文本
                page_text = page.extract_text()
                if page_text:
                    text_content.append(page_text)
                    
                    # 创建文本片段
                    chunk_id = self._generate_chunk_id("pdf_text", 0, page_num)
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        content=page_text,
                        chunk_type="text",
                        page_number=page_num,
                        metadata={"source": str(file_path)}
                    ))
                
                # 尝试提取表格（简化版）
                tables.extend(self._extract_tables_from_page(page, page_num, str(file_path)))
            
            metadata.text_content = "\n\n".join(text_content)
            
        except Exception as e:
            logger.error(f"Failed to parse PDF: {e}")
            raise
        
        return ParsedDocument(
            metadata=metadata,
            text_content=metadata.text_content,
            chunks=chunks,
            tables=tables
        )
    
    def _extract_tables_from_page(self, page, page_num: int, file_path: str) -> List[TableData]:
        """从页面提取表格"""
        tables = []
        
        try:
            # 使用pdfplumber或tabula的简化方法
            # 这里可以集成pdfplumber获取更准确的表格
            pass
        except Exception as e:
            logger.warning(f"Failed to extract tables from page {page_num}: {e}")
        
        return tables


class WordLoader(BaseLoader):
    """Word文档加载器"""
    
    def __init__(self):
        self._supported = True
        try:
            from docx import Document
            from docx.table import Table
            from docx.text.paragraph import Paragraph
            self._Document = Document
        except ImportError:
            logger.warning("python-docx not installed")
            self._supported = False
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """解析Word文档"""
        if not self._supported:
            raise ImportError("python-docx not installed")
        
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        metadata = DocumentMetadata(
            file_name=file_path.name,
            file_type="docx",
            file_size=file_path.stat().st_size,
            created_at=datetime.fromtimestamp(file_path.stat().st_ctime).isoformat(),
            modified_at=datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
        )
        
        chunks = []
        tables = []
        text_content = []
        
        try:
            doc = self._Document(str(file_path))
            
            # 获取文档属性
            if doc.core_properties.title:
                metadata.title = doc.core_properties.title
            if doc.core_properties.author:
                metadata.author = doc.core_properties.author
            
            metadata.page_count = len(doc.element.body)  # 近似页数
            
            table_index = 0
            for element in doc.element.body:
                # 处理段落
                paragraphs = doc.paragraphs
                for para in paragraphs:
                    if para.text.strip():
                        text_content.append(para.text)
                        
                        chunk_id = self._generate_chunk_id("docx_para", len(chunks))
                        chunks.append(DocumentChunk(
                            chunk_id=chunk_id,
                            content=para.text,
                            chunk_type="text",
                            metadata={"source": str(file_path)}
                        ))
                
                # 处理表格
                for table in doc.tables:
                    table_data = self._parse_table(table, table_index, str(file_path))
                    if table_data:
                        tables.append(table_data)
                        
                        # 将表格转为Markdown文本
                        table_text = self._table_to_markdown(table_data)
                        text_content.append(table_text)
                        
                        chunks.append(DocumentChunk(
                            chunk_id=self._generate_chunk_id("docx_table", table_index),
                            content=table_text,
                            chunk_type="table",
                            metadata={"source": str(file_path), "table_index": table_index}
                        ))
                        table_index += 1
            
            metadata.text_content = "\n\n".join(text_content)
            
        except Exception as e:
            logger.error(f"Failed to parse Word document: {e}")
            raise
        
        return ParsedDocument(
            metadata=metadata,
            text_content=metadata.text_content,
            chunks=chunks,
            tables=tables
        )
    
    def _parse_table(self, table: 'Table', table_index: int, file_path: str) -> Optional[TableData]:
        """解析表格"""
        try:
            headers = []
            rows = []
            
            for i, row in enumerate(table.rows):
                cells = [cell.text.strip() for cell in row.cells]
                if i == 0:
                    headers = cells
                else:
                    rows.append(cells)
            
            if not headers and not rows:
                return None
            
            return TableData(
                headers=headers,
                rows=rows,
                table_index=table_index
            )
        except Exception as e:
            logger.warning(f"Failed to parse table {table_index}: {e}")
            return None
    
    def _table_to_markdown(self, table: TableData) -> str:
        """将表格转为Markdown格式"""
        if not table.headers and not table.rows:
            return ""
        
        lines = []
        
        # 表头
        lines.append("| " + " | ".join(table.headers) + " |")
        
        # 分隔线
        lines.append("| " + " | ".join(["---"] * len(table.headers)) + " |")
        
        # 数据行
        for row in table.rows:
            lines.append("| " + " | ".join(row) + " |")
        
        return "\n".join(lines)


class ExcelLoader(BaseLoader):
    """Excel文档加载器"""
    
    def __init__(self):
        self._supported = True
        try:
            from openpyxl import load_workbook
            self._load_workbook = load_workbook
        except ImportError:
            logger.warning("openpyxl not installed")
            self._supported = False
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """解析Excel文档"""
        if not self._supported:
            raise ImportError("openpyxl not installed")
        
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        metadata = DocumentMetadata(
            file_name=file_path.name,
            file_type="xlsx",
            file_size=file_path.stat().st_size,
            created_at=datetime.fromtimestamp(file_path.stat().st_ctime).isoformat(),
            modified_at=datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
        )
        
        chunks = []
        tables = []
        text_content = []
        
        try:
            wb = self._load_workbook(str(file_path), data_only=True)
            metadata.custom_fields["sheet_names"] = wb.sheetnames
            metadata.page_count = len(wb.sheetnames)
            
            for sheet_idx, sheet_name in enumerate(wb.sheetnames):
                sheet = wb[sheet_name]
                
                # 提取表格数据
                table_data = self._parse_sheet(sheet, sheet_idx)
                if table_data:
                    tables.append(table_data)
                    
                    # 转为Markdown
                    table_text = self._table_to_markdown(table_data, sheet_name)
                    text_content.append(f"## Sheet: {sheet_name}\n{table_text}")
                    
                    chunks.append(DocumentChunk(
                        chunk_id=self._generate_chunk_id("excel_sheet", sheet_idx),
                        content=table_text,
                        chunk_type="table",
                        metadata={"source": str(file_path), "sheet_name": sheet_name}
                    ))
                    
                    # 逐行向量化
                    for row_idx, row in enumerate(table_data.rows[1:], 1):
                        row_text = " | ".join(row)
                        if row_text.strip():
                            chunks.append(DocumentChunk(
                                chunk_id=f"excel_{sheet_name}_row_{row_idx}",
                                content=row_text,
                                chunk_type="text",
                                metadata={"source": str(file_path), "sheet_name": sheet_name, "row": row_idx}
                            ))
            
            metadata.text_content = "\n\n".join(text_content)
            
        except Exception as e:
            logger.error(f"Failed to parse Excel: {e}")
            raise
        
        return ParsedDocument(
            metadata=metadata,
            text_content=metadata.text_content,
            chunks=chunks,
            tables=tables
        )
    
    def _parse_sheet(self, sheet, sheet_idx: int) -> Optional[TableData]:
        """解析工作表"""
        try:
            rows_data = []
            headers = []
            
            for row_idx, row in enumerate(sheet.iter_rows(values_only=True)):
                row_data = [str(cell) if cell is not None else "" for cell in row]
                if row_idx == 0:
                    headers = row_data
                else:
                    rows_data.append(row_data)
            
            if not headers and not rows_data:
                return None
            
            return TableData(
                headers=headers,
                rows=rows_data,
                table_index=sheet_idx
            )
        except Exception as e:
            logger.warning(f"Failed to parse sheet {sheet_idx}: {e}")
            return None
    
    def _table_to_markdown(self, table: TableData, sheet_name: str = "") -> str:
        """将表格转为Markdown格式"""
        if not table.headers and not table.rows:
            return ""
        
        lines = []
        
        lines.append("| " + " | ".join(table.headers) + " |")
        lines.append("| " + " | ".join(["---"] * len(table.headers)) + " |")
        
        for row in table.rows:
            lines.append("| " + " | ".join(row) + " |")
        
        return "\n".join(lines)


class ImageLoader(BaseLoader):
    """图片加载器 - 支持OCR识别"""
    
    def __init__(self):
        self._supported = True
        self._ocr_engine = None
        self._init_ocr()
    
    def _init_ocr(self):
        """初始化OCR引擎"""
        try:
            # 尝试使用PaddleOCR
            from paddleocr import PaddleOCR
            self._ocr_engine = "paddle"
            self._paddleocr = PaddleOCR(use_angle_cls=True, lang='ch')
            logger.info("Using PaddleOCR for image recognition")
        except ImportError:
            try:
                # 回退到Tesseract
                import pytesseract
                from PIL import Image
                self._ocr_engine = "tesseract"
                self._pytesseract = pytesseract
                self._Image = Image
                logger.info("Using Tesseract for image recognition")
            except ImportError:
                logger.warning("No OCR engine available")
                self._supported = False
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """解析图片文件"""
        if not self._supported:
            raise ImportError("No OCR engine available")
        
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        metadata = DocumentMetadata(
            file_name=file_path.name,
            file_type=file_path.suffix.lower().replace(".", ""),
            file_size=file_path.stat().st_size,
            created_at=datetime.fromtimestamp(file_path.stat().st_ctime).isoformat(),
            modified_at=datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
        )
        
        chunks = []
        images = []
        text_content = []
        
        try:
            if self._ocr_engine == "paddle":
                result = self._paddleocr.ocr(str(file_path), cls=True)
                
                if result and result[0]:
                    ocr_text_lines = []
                    for line in result[0]:
                        text = line[1][0]
                        ocr_text_lines.append(text)
                    
                    ocr_text = "\n".join(ocr_text_lines)
                    text_content.append(ocr_text)
                    
                    # 创建片段
                    chunk_id = self._generate_chunk_id("img_ocr", 0)
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        content=ocr_text,
                        chunk_type="image",
                        metadata={"source": str(file_path)}
                    ))
                    
                    # 图片信息
                    images.append(ImageData(
                        image_id=chunk_id,
                        image_path=str(file_path),
                        ocr_text=ocr_text
                    ))
                    
            elif self._ocr_engine == "tesseract":
                img = self._Image.open(str(file_path))
                ocr_text = self._pytesseract.image_to_string(img, lang='chi_sim+eng')
                
                if ocr_text.strip():
                    text_content.append(ocr_text)
                    
                    chunk_id = self._generate_chunk_id("img_ocr", 0)
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        content=ocr_text,
                        chunk_type="image",
                        metadata={"source": str(file_path)}
                    ))
                    
                    images.append(ImageData(
                        image_id=chunk_id,
                        image_path=str(file_path),
                        ocr_text=ocr_text
                    ))
            
            metadata.text_content = "\n\n".join(text_content)
            
        except Exception as e:
            logger.error(f"Failed to parse image: {e}")
            raise
        
        return ParsedDocument(
            metadata=metadata,
            text_content=metadata.text_content,
            chunks=chunks,
            images=images
        )


class DocumentLoaderFactory:
    """文档加载器工厂"""
    
    _loaders = {
        ".pdf": PDFLoader,
        ".docx": WordLoader,
        ".doc": WordLoader,
        ".xlsx": ExcelLoader,
        ".xls": ExcelLoader,
        ".png": ImageLoader,
        ".jpg": ImageLoader,
        ".jpeg": ImageLoader,
        ".gif": ImageLoader,
        ".bmp": ImageLoader,
    }
    
    @classmethod
    def get_loader(cls, file_path: str) -> BaseLoader:
        """获取对应的文档加载器"""
        file_path = Path(file_path)
        extension = file_path.suffix.lower()
        
        loader_class = cls._loaders.get(extension)
        if not loader_class:
            raise ValueError(f"Unsupported file type: {extension}")
        
        return loader_class()
    
    @classmethod
    async def parse(cls, file_path: str) -> ParsedDocument:
        """解析文档（自动选择加载器）"""
        loader = cls.get_loader(file_path)
        return await loader.parse(file_path)
    
    @classmethod
    def supported_extensions(cls) -> List[str]:
        """获取支持的文件扩展名"""
        return list(cls._loaders.keys())


# 全局单例
_document_loader_factory = DocumentLoaderFactory()


async def parse_document(file_path: str) -> ParsedDocument:
    """解析文档的便捷函数"""
    return await _document_loader_factory.parse(file_path)


def get_supported_extensions() -> List[str]:
    """获取支持的文件扩展名"""
    return _document_loader_factory.supported_extensions()
