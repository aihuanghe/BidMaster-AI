"""
文档解析服务
支持PDF/Word/Excel/PPT/图片(OCR)等多种文档格式的解析
"""

import os
import io
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)


class DocumentParser:
    """文档解析器"""
    
    # 支持的文档类型和对应的解析方法
    PARSERS = {
        '.pdf': 'parse_pdf',
        '.docx': 'parse_word',
        '.doc': 'parse_word',
        '.xlsx': 'parse_excel',
        '.xls': 'parse_excel',
        '.pptx': 'parse_powerpoint',
        '.ppt': 'parse_powerpoint',
        '.txt': 'parse_text',
        '.png': 'parse_image',
        '.jpg': 'parse_image',
        '.jpeg': 'parse_image',
    }
    
    def __init__(self):
        self.max_file_size = settings.MAX_FILE_SIZE
    
    async def parse(self, file_path: str) -> Dict[str, Any]:
        """
        解析文档
        返回解析后的文本内容和元数据
        """
        ext = Path(file_path).suffix.lower()
        
        if ext not in self.PARSERS:
            raise ValueError(f"不支持的文档类型: {ext}")
        
        parser_method = getattr(self, self.PARSERS[ext])
        return await parser_method(file_path)
    
    async def parse_pdf(self, file_path: str) -> Dict[str, Any]:
        """解析PDF文档"""
        try:
            from pypdf import PdfReader
            
            text_parts = []
            metadata = {}
            
            reader = PdfReader(file_path)
            
            # 获取PDF元数据
            if reader.metadata:
                metadata = {
                    'title': reader.metadata.get('/Title', ''),
                    'author': reader.metadata.get('/Author', ''),
                    'creator': reader.metadata.get('/Creator', ''),
                    'producer': reader.metadata.get('/Producer', ''),
                }
            
            # 提取每页文本
            for i, page in enumerate(reader.pages):
                text_parts.append(page.extract_text())
            
            return {
                'text': '\n\n'.join(text_parts),
                'page_count': len(reader.pages),
                'metadata': metadata
            }
        except Exception as e:
            logger.error(f"PDF解析失败: {e}")
            raise
    
    async def parse_word(self, file_path: str) -> Dict[str, Any]:
        """解析Word文档"""
        try:
            from docx import Document
            
            doc = Document(file_path)
            text_parts = []
            
            # 提取段落
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # 提取表格
            for table in doc.tables:
                for row in table.rows:
                    row_text = ' | '.join([cell.text for cell in row.cells])
                    if row_text.strip():
                        text_parts.append(row_text)
            
            # 获取核心属性
            core_props = doc.core_properties
            metadata = {
                'title': core_props.title or '',
                'author': core_props.author or '',
                'subject': core_props.subject or '',
                'keywords': core_props.keywords or '',
            }
            
            return {
                'text': '\n\n'.join(text_parts),
                'page_count': None,
                'metadata': metadata
            }
        except Exception as e:
            logger.error(f"Word解析失败: {e}")
            raise
    
    async def parse_excel(self, file_path: str) -> Dict[str, Any]:
        """解析Excel文档"""
        try:
            from openpyxl import load_workbook
            
            text_parts = []
            metadata = {}
            
            wb = load_workbook(file_path, data_only=True)
            
            # 获取工作表名称
            sheet_names = wb.sheetnames
            metadata['sheet_names'] = sheet_names
            
            # 读取每个工作表
            for sheet_name in sheet_names:
                ws = wb[sheet_name]
                text_parts.append(f"\n=== {sheet_name} ===\n")
                
                for row in ws.iter_rows(values_only=True):
                    row_text = ' | '.join([str(cell) if cell is not None else '' for cell in row])
                    if row_text.strip():
                        text_parts.append(row_text)
            
            return {
                'text': '\n\n'.join(text_parts),
                'page_count': len(sheet_names),
                'metadata': metadata
            }
        except Exception as e:
            logger.error(f"Excel解析失败: {e}")
            raise
    
    async def parse_powerpoint(self, file_path: str) -> Dict[str, Any]:
        """解析PPT文档"""
        try:
            from pptx import Presentation
            
            text_parts = []
            
            prs = Presentation(file_path)
            
            # 遍历幻灯片
            for i, slide in enumerate(prs.slides):
                text_parts.append(f"\n=== 幻灯片 {i+1} ===\n")
                
                # 提取形状中的文本
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        text_parts.append(shape.text)
                    
                    # 提取表格
                    if shape.has_table:
                        for row in shape.table.rows:
                            row_text = ' | '.join([cell.text for cell in row.cells])
                            text_parts.append(row_text)
            
            return {
                'text': '\n\n'.join(text_parts),
                'page_count': len(prs.slides),
                'metadata': {}
            }
        except Exception as e:
            logger.error(f"PPT解析失败: {e}")
            raise
    
    async def parse_text(self, file_path: str) -> Dict[str, Any]:
        """解析纯文本文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            # 估算页数（每3000字符为一页）
            page_count = max(1, len(text) // 3000)
            
            return {
                'text': text,
                'page_count': page_count,
                'metadata': {}
            }
        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    text = f.read()
                return {
                    'text': text,
                    'page_count': max(1, len(text) // 3000),
                    'metadata': {}
                }
            except Exception as e:
                logger.error(f"文本文件解析失败: {e}")
                raise
        except Exception as e:
            logger.error(f"文本文件解析失败: {e}")
            raise
    
    async def parse_image(self, file_path: str) -> Dict[str, Any]:
        """解析图片（OCR）"""
        try:
            import pytesseract
            from PIL import Image
            
            # 打开图片
            image = Image.open(file_path)
            
            # OCR识别
            text = pytesseract.image_to_string(image, lang='chi_sim+eng')
            
            # 获取图片元数据
            metadata = {
                'width': image.width,
                'height': image.height,
                'format': image.format,
                'mode': image.mode,
            }
            
            return {
                'text': text,
                'page_count': 1,
                'metadata': metadata
            }
        except Exception as e:
            logger.error(f"图片OCR解析失败: {e}")
            raise
    
    async def parse_with_ocr_fallback(self, file_path: str) -> Dict[str, Any]:
        """带OCR回退的解析"""
        ext = Path(file_path).suffix.lower()
        
        # 首先尝试直接解析
        if ext in ['.pdf', '.docx', '.xlsx', '.pptx', '.txt']:
            try:
                return await self.parse(file_path)
            except Exception as e:
                logger.warning(f"直接解析失败，尝试OCR: {e}")
        
        # 回退到OCR
        if ext in ['.png', '.jpg', '.jpeg', '.pdf']:
            return await self.parse_image(file_path)
        
        raise ValueError(f"无法解析文档类型: {ext}")


# 全局文档解析器实例
document_parser = DocumentParser()


def get_document_parser() -> DocumentParser:
    """获取文档解析器"""
    return document_parser
