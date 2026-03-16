"""
表格提取服务
从PDF/Word/Excel中提取表格数据
"""

import os
import io
import json
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class TableCell(BaseModel):
    """表格单元格"""
    text: str
    row: int
    col: int
    is_header: bool = False
    is_merged: bool = False
    row_span: int = 1
    col_span: int = 1


class TableRow(BaseModel):
    """表格行"""
    cells: List[TableCell]


class ExtractedTable(BaseModel):
    """提取的表格"""
    table_id: str
    table_index: int
    sheet_name: Optional[str] = None
    page_number: Optional[int] = None
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)
    row_count: int = 0
    col_count: int = 0
    bounding_box: Optional[Dict[str, float]] = None
    raw_cells: List[TableCell] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TableExtractionResult(BaseModel):
    """表格提取结果"""
    file_path: str
    tables: List[ExtractedTable] = Field(default_factory=list)
    total_tables: int = 0
    extraction_time: float = 0
    success: bool = True
    error_message: Optional[str] = None


class TableExtractor:
    """表格提取器基类"""
    
    async def extract(self, file_path: str) -> TableExtractionResult:
        """提取表格"""
        raise NotImplementedError


class PDFTableExtractor(TableExtractor):
    """PDF表格提取器"""
    
    def __init__(self):
        self._pdfplumber_available = False
        self._try_import_pdfplumber()
    
    def _try_import_pdfplumber(self):
        """尝试导入pdfplumber"""
        try:
            import pdfplumber
            self._pdfplumber = pdfplumber
            self._pdfplumber_available = True
            logger.info("Using pdfplumber for PDF table extraction")
        except ImportError:
            logger.warning("pdfplumber not installed, using fallback method")
    
    async def extract(self, file_path: str) -> TableExtractionResult:
        """从PDF中提取表格"""
        import time
        start_time = time.time()
        
        result = TableExtractionResult(file_path=file_path)
        
        try:
            if self._pdfplumber_available:
                tables = self._extract_with_pdfplumber(file_path)
            else:
                tables = self._extract_with_pypdf(file_path)
            
            result.tables = tables
            result.total_tables = len(tables)
            result.success = True
            
        except Exception as e:
            logger.error(f"Failed to extract tables from PDF: {e}")
            result.success = False
            result.error_message = str(e)
        
        result.extraction_time = time.time() - start_time
        return result
    
    def _extract_with_pdfplumber(self, file_path: str) -> List[ExtractedTable]:
        """使用pdfplumber提取表格"""
        tables = []
        
        with self._pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                page_tables = page.extract_tables()
                
                for table_idx, table in enumerate(page_tables):
                    if not table:
                        continue
                    
                    extracted_table = self._convert_table_data(
                        table,
                        table_idx,
                        page_num
                    )
                    tables.append(extracted_table)
        
        return tables
    
    def _extract_with_pypdf(self, 
使用pypdf作为备选方案提取表格"""
        tables = []
        
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        
        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if text:
                # 简单的表格检测 - 查找表格模式
                lines = text.split('\n')
                table_data = self._detect_table_pattern(lines)
                
                if table_data:
                    extracted_table = self._convert_table_data(
                        table_data,
                        len(tables),
                        page_num
                    )
                    tables.append(extracted_table)
        
        return tables
    
    def _detect_table_pattern(self, lines: List[str]) -> Optional[List[List[str]]]:
        """检测表格模式"""
        # 查找由分隔符（如|、-、空格）分隔的行
        table_data = []
        
        for line in lines:
            if '|' in line:
                cells = [c.strip() for c in line.split('|')]
                cells = [c for c in cells if c]
                if cells:
                    table_data.append(cells)
            elif all(c in line for c in ['\t', ' ']):
                cells = line.split()
                if len(cells) >= 2:
                    table_data.append(cells)
        
        return table_data if len(table_data) > 1 else None
    
    def _convert_table_data(
        self,
        table: List[List[Any]],
        table_index: int,
        page_number: Optional[int] = None
    ) -> ExtractedTable:
        """转换表格数据"""
        headers = []
        rows = []
        
        if table and len(table) > 0:
            # 第一行作为表头
            headers = [str(cell) if cell else "" for cell in table[0]]
            
            # 其余为数据行
            for row in table[1:]:
                row_data = [str(cell) if cell else "" for cell in row]
                # 补齐列数
                while len(row_data) < len(headers):
                    row_data.append("")
                rows.append(row_data[:len(headers)])
        
        return ExtractedTable(
            table_id=f"pdf_table_{page_number}_{table_index}",
            table_index=table_index,
            page_number=page_number,
            headers=headers,
            rows=rows,
            row_count=len(rows),
            col_count=len(headers)
        )


class WordTableExtractor(TableExtractor):
    """Word表格提取器"""
    
    def __init__(self):
        self._supported = True
        try:
            from docx import Document
            self._Document = Document
        except ImportError:
            self._supported = False
    
    async def extract(self, file_path: str) -> TableExtractionResult:
        """从Word文档提取表格"""
        import time
        start_time = time.time()
        
        result = TableExtractionResult(file_path=file_path)
        
        if not self._supported:
            result.success = False
            result.error_message = "python-docx not installed"
            return result
        
        try:
            doc = self._Document(file_path)
            
            for table_idx, table in enumerate(doc.tables):
                extracted_table = self._extract_table(table, table_idx)
                result.tables.append(extracted_table)
            
            result.total_tables = len(result.tables)
            result.success = True
            
        except Exception as e:
            logger.error(f"Failed to extract tables from Word: {e}")
            result.success = False
            result.error_message = str(e)
        
        result.extraction_time = time.time() - start_time
        return result
    
    def _extract_table(self, table, table_index: int) -> ExtractedTable:
        """提取单个表格"""
        headers = []
        rows = []
        raw_cells = []
        
        for row_idx, row in enumerate(table.rows):
            cells = [cell.text.strip() for cell in row.cells]
            
            if row_idx == 0:
                headers = cells
            else:
                rows.append(cells)
            
            # 记录原始单元格
            for col_idx, cell in enumerate(row.cells):
                raw_cells.append(TableCell(
                    text=cell.text.strip(),
                    row=row_idx,
                    col=col_idx,
                    is_header=(row_idx == 0)
                ))
        
        return ExtractedTable(
            table_id=f"docx_table_{table_index}",
            table_index=table_index,
            headers=headers,
            rows=rows,
            row_count=len(rows),
            col_count=len(headers),
            raw_cells=raw_cells
        )


class ExcelTableExtractor(TableExtractor):
    """Excel表格提取器"""
    
    def __init__(self):
        self._supported = True
        try:
            from openpyxl import load_workbook
            self._load_workbook = load_workbook
        except ImportError:
            self._supported = False
    
    async def extract(self, file_path: str) -> TableExtractionResult:
        """从Excel提取表格"""
        import time
        start_time = time.time()
        
        result = TableExtractionResult(file_path=file_path)
        
        if not self._supported:
            result.success = False
            result.error_message = "openpyxl not installed"
            return result
        
        try:
            wb = self._load_workbook(file_path, data_only=True)
            
            for sheet_idx, sheet_name in enumerate(wb.sheetnames):
                sheet = wb[sheet_name]
                extracted_table = self._extract_sheet(sheet, sheet_idx, sheet_name)
                result.tables.append(extracted_table)
            
            result.total_tables = len(result.tables)
            result.success = True
            
        except Exception as e:
            logger.error(f"Failed to extract tables from Excel: {e}")
            result.success = False
            result.error_message = str(e)
        
        result.extraction_time = time.time() - start_time
        return result
    
    def _extract_sheet(self, sheet, sheet_index: int, sheet_name: str) -> ExtractedTable:
        """提取工作表"""
        headers = []
        rows = []
        
        for row_idx, row in enumerate(sheet.iter_rows(values_only=True)):
            row_data = [str(cell) if cell is not None else "" for cell in row]
            
            if row_idx == 0:
                headers = row_data
            else:
                rows.append(row_data)
        
        return ExtractedTable(
            table_id=f"excel_{sheet_name}_{sheet_index}",
            table_index=sheet_index,
            sheet_name=sheet_name,
            headers=headers,
            rows=rows,
            row_count=len(rows),
            col_count=len(headers)
        )


class TableExtractorFactory:
    """表格提取器工厂"""
    
    _extractors = {
        ".pdf": PDFTableExtractor,
        ".docx": WordTableExtractor,
        ".doc": WordTableExtractor,
        ".xlsx": ExcelTableExtractor,
        ".xls": ExcelTableExtractor,
    }
    
    @classmethod
    def get_extractor(cls, file_path: str) -> TableExtractor:
        """获取对应的表格提取器"""
        from pathlib import Path
        ext = Path(file_path).suffix.lower()
        
        extractor_class = cls._extractors.get(ext)
        if not extractor_class:
            raise ValueError(f"Unsupported file type for table extraction: {ext}")
        
        return extractor_class()
    
    @classmethod
    async def extract(cls, file_path: str) -> TableExtractionResult:
        """提取表格"""
        extractor = cls.get_extractor(file_path)
        return await extractor.extract(file_path)


# 便捷函数
async def extract_tables(file_path: str) -> TableExtractionResult:
    """提取表格的便捷函数"""
    return await TableExtractorFactory.extract(file_path)


def table_to_html(table: ExtractedTable) -> str:
    """将表格转换为HTML"""
    html = ['<table class="data-table">']
    
    # 表头
    if table.headers:
        html.append('<thead><tr>')
        for header in table.headers:
            html.append(f'<th>{header}</th>')
        html.append('</tr></thead>')
    
    # 数据行
    html.append('<tbody>')
    for row in table.rows:
        html.append('<tr>')
        for cell in row:
            html.append(f'<td>{cell}</td>')
        html.append('</tr>')
    html.append('</tbody>')
    
    html.append('</table>')
    
    return '\n'.join(html)


def table_to_csv(table: ExtractedTable) -> str:
    """将表格转换为CSV"""
    import csv
    import io
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    if table.headers:
        writer.writerow(table.headers)
    
    for row in table.rows:
        writer.writerow(row)
    
    return output.getvalue()


def table_to_json(table: ExtractedTable) -> Dict[str, Any]:
    """将表格转换为JSON"""
    return {
        "table_id": table.table_id,
        "headers": table.headers,
        "rows": table.rows,
        "row_count": table.row_count,
        "col_count": table.col_count,
        "metadata": table.metadata
    }
