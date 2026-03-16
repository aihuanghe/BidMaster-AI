"""
导出服务
支持Word、PDF、Excel格式导出
"""

import io
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ExportFormat(str, Enum):
    """导出格式"""
    WORD = "word"
    PDF = "pdf"
    EXCEL = "excel"
    MARKDOWN = "markdown"


class ExportRequest(BaseModel):
    """导出请求"""
    tender_id: str
    format: ExportFormat
    sections: List[str] = Field(default_factory=list)  # 要导出的章节ID
    include_citations: bool = True
    include_cover: bool = True
    include_toc: bool = True


class ExportResult(BaseModel):
    """导出结果"""
    file_path: str
    file_name: str
    format: ExportFormat
    size: int
    download_url: Optional[str] = None


class ExportService:
    """导出服务"""
    
    def __init__(self, storage_path: str = "./exports"):
        self.storage_path = storage_path
    
    async def export(
        self,
        request: ExportRequest,
        sections_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> ExportResult:
        """执行导出"""
        
        if request.format == ExportFormat.WORD:
            return await self._export_word(request, sections_data, metadata)
        elif request.format == ExportFormat.PDF:
            return await self._export_pdf(request, sections_data, metadata)
        elif request.format == ExportFormat.EXCEL:
            return await self._export_excel(request, sections_data, metadata)
        elif request.format == ExportFormat.MARKDOWN:
            return await self._export_markdown(request, sections_data, metadata)
        
        raise ValueError(f"Unsupported format: {request.format}")
    
    async def _export_word(
        self,
        request: ExportRequest,
        sections_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> ExportResult:
        """导出Word文档"""
        
        try:
            from docx import Document
            from docx.shared import Inches, Pt, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH
        except ImportError:
            raise ImportError("python-docx not installed")
        
        doc = Document()
        
        # 添加封面
        if request.include_cover:
            self._add_cover_page(doc, metadata or {})
        
        # 添加目录
        if request.include_toc:
            self._add_toc(doc, sections_data)
        
        # 添加章节内容
        for section in sections_data.get("sections", []):
            self._add_section(doc, section, request.include_citations)
        
        # 添加引用附录
        if request.include_citations:
            self._add_references(doc, sections_data.get("citations", []))
        
        # 保存文件
        file_name = f"投标文件_{request.tender_id}_{datetime.now().strftime('%Y%m%d')}.docx"
        file_path = f"{self.storage_path}/{file_name}"
        
        import os
        os.makedirs(self.storage_path, exist_ok=True)
        
        doc.save(file_path)
        
        return ExportResult(
            file_path=file_path,
            file_name=file_name,
            format=ExportFormat.WORD,
            size=os.path.getsize(file_path)
        )
    
    def _add_cover_page(self, doc, metadata: Dict[str, Any]):
        """添加封面页"""
        
        # 标题
        title = doc.add_heading('', level=0)
        run = title.add_run('投 标 文 件')
        run.font.size = Pt(44)
        run.bold = True
        
        # 项目名称
        doc.add_paragraph()
        doc.add_paragraph()
        
        if metadata.get("project_name"):
            p = doc.add_paragraph()
            run = p.add_run(f'项目名称：{metadata["project_name"]}')
            run.font.size = Pt(18)
        
        if metadata.get("tender_title"):
            p = doc.add_paragraph()
            run = p.add_run(f'招标编号：{metadata.get("tender_title", "")}')
            run.font.size = Pt(16)
        
        # 投标单位
        doc.add_paragraph()
        doc.add_paragraph()
        doc.add_paragraph()
        
        p = doc.add_paragraph()
        run = p.add_run('投标单位：________________')
        run.font.size = Pt(14)
        
        # 日期
        p = doc.add_paragraph()
        run = p.add_run(f'日期：{datetime.now().strftime("%Y年%m月%d日")}')
        run.font.size = Pt(14)
        
        # 分页
        doc.add_page_break()
    
    def _add_toc(self, doc, sections_data: Dict[str, Any]):
        """添加目录"""
        
        doc.add_heading('目 录', level=1)
        
        for i, section in enumerate(sections_data.get("sections", []), 1):
            title = section.get("title", "")
            doc.add_paragraph(f'{i}. {title}')
        
        doc.add_page_break()
    
    def _add_section(self, doc, section: Dict[str, Any], include_citations: bool):
        """添加章节"""
        
        # 章节标题
        level = section.get("level", 1)
        title = section.get("title", "")
        doc.add_heading(title, level=min(level, 3))
        
        # 章节内容
        content = section.get("content", "")
        if content:
            # 处理Markdown格式
            content = self._convert_markdown_to_docx(doc, content)
        
        # 引用
        if include_citations:
            citations = section.get("citations", [])
            if citations:
                self._add_section_citations(doc, citations)
        
        doc.add_paragraph()
    
    def _convert_markdown_to_docx(self, doc, text: str):
        """将Markdown转换为Word内容"""
        
        lines = text.split('\n')
        
        for line in lines:
            line = line.strip()
            
            if not line:
                doc.add_paragraph()
                continue
            
            # 标题
            if line.startswith('## '):
                doc.add_heading(line[3:], level=2)
            elif line.startswith('### '):
                doc.add_heading(line[4:], level=3)
            elif line.startswith('# '):
                doc.add_heading(line[2:], level=1)
            # 列表
            elif line.startswith('- ') or line.startswith('* '):
                doc.add_paragraph(line, style='List Bullet')
            # 表格
            elif '|' in line:
                self._add_table_from_markdown(doc, line, lines)
                break  # 表格处理后跳过后续行
            # 段落
            else:
                doc.add_paragraph(line)
    
    def _add_table_from_markdown(self, doc, first_line: str, lines: List[str]):
        """从Markdown表格添加Word表格"""
        
        tables_lines = []
        for line in lines:
            if '|' in line:
                tables_lines.append(line)
            else:
                break
        
        if not tables_lines:
            return
        
        # 解析表头
        headers = [h.strip() for h in tables_lines[0].split('|') if h.strip()]
        
        # 创建表格
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = 'Table Grid'
        
        # 添加表头
        header_cells = table.rows[0].cells
        for i, header in enumerate(headers):
            header_cells[i].text = header
        
        # 添加数据行
        for line in tables_lines[2:]:  # 跳过表头和分隔线
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) == len(headers):
                row = table.add_row()
                for i, cell in enumerate(cells):
                    row.cells[i].text = cell
    
    def _add_section_citations(self, doc, citations: List[Dict[str, Any]]):
        """添加章节引用"""
        
        doc.add_paragraph()
        
        for i, citation in enumerate(citations, 1):
            source = citation.get("source", "")
            content = citation.get("content", "")[:100]
            
            p = doc.add_paragraph(f'[^{i}^] {source}: {content}...', style='Citation')
    
    def _add_references(self, doc, citations: List[Dict[str, Any]]):
        """添加参考文献"""
        
        doc.add_heading('参考文献', level=2)
        
        for i, citation in enumerate(citations, 1):
            source = citation.get("source", "")
            p = doc.add_paragraph(f'[{i}] {source}')
    
    async def _export_pdf(
        self,
        request: ExportRequest,
        sections_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> ExportResult:
        """导出PDF文档"""
        
        # 先导出Word，再转换为PDF
        word_result = await self._export_word(request, sections_data, metadata)
        
        # 转换为PDF
        # 注意：需要安装libreoffice或使用其他PDF转换工具
        # 这里简化处理，返回Word文件
        logger.info("PDF export requires additional setup, returning Word document")
        
        return word_result
    
    async def _export_excel(
        self,
        request: ExportRequest,
        sections_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> ExportResult:
        """导出Excel"""
        
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment
        except ImportError:
            raise ImportError("openpyxl not installed")
        
        wb = Workbook()
        
        # 删除默认sheet
        if 'Sheet' in wb.sheetnames:
            del wb['Sheet']
        
        # 创建章节工作表
        for section in sections_data.get("sections", []):
            sheet = wb.create_sheet(title=section.get("title", "Sheet")[:31])
            
            # 添加内容
            content = section.get("content", "")
            
            # 尝试解析表格
            if '|' in content:
                lines = [l for l in content.split('\n') if '|' in l]
                
                for line in lines:
                    cells = [c.strip() for c in line.split('|') if c.strip()]
                    
                    row = []
                    for cell in cells:
                        row.append(cell)
                    
                    sheet.append(row)
            else:
                # 普通文本
                for line in content.split('\n'):
                    if line.strip():
                        sheet.append([line.strip()])
        
        # 点对点应答表
        if sections_data.get("response_table"):
            ws = wb.create_sheet(title="点对点应答")
            
            # 表头
            ws.append(["序号", "招标要求", "我方响应", "证明材料"])
            
            # 数据
            for i, item in enumerate(sections_data["response_table"], 1):
                ws.append([
                    i,
                    item.get("requirement", ""),
                    item.get("response", ""),
                    item.get("reference", "")
                ])
        
        # 保存文件
        file_name = f"投标文件_{request.tender_id}_{datetime.now().strftime('%Y%m%d')}.xlsx"
        file_path = f"{self.storage_path}/{file_name}"
        
        import os
        os.makedirs(self.storage_path, exist_ok=True)
        
        wb.save(file_path)
        
        return ExportResult(
            file_path=file_path,
            file_name=file_name,
            format=ExportFormat.EXCEL,
            size=os.path.getsize(file_path)
        )
    
    async def _export_markdown(
        self,
        request: ExportRequest,
        sections_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> ExportResult:
        """导出Markdown"""
        
        lines = []
        
        # 添加封面
        if request.include_cover:
            lines.append("# 投标文件\n")
            
            if metadata:
                lines.append(f"**项目名称**: {metadata.get('project_name', '')}")
                lines.append(f"**招标编号**: {metadata.get('tender_title', '')}")
                lines.append(f"**日期**: {datetime.now().strftime('%Y-%m-%d')}")
            
            lines.append("\n---\n")
        
        # 添加目录
        if request.include_toc:
            lines.append("## 目录\n")
            for i, section in enumerate(sections_data.get("sections", []), 1):
                lines.append(f"{i}. [{section.get('title', '')}](#{section.get('title', '').lower()})")
            lines.append("\n---\n")
        
        # 添加章节
        for section in sections_data.get("sections", []):
            title = section.get("title", "")
            level = section.get("level", 1)
            
            # 添加对应数量的#
            heading = "#" * min(level, 6) + " " + title
            lines.append(heading)
            lines.append("")
            
            content = section.get("content", "")
            if content:
                lines.append(content)
                lines.append("")
            
            # 引用
            if request.include_citations:
                citations = section.get("citations", [])
                for i, citation in enumerate(citations, 1):
                    source = citation.get("source", "")
                    lines.append(f"[^{i}^]: {source}")
                lines.append("")
        
        # 添加参考文献
        if request.include_citations:
            all_citations = sections_data.get("citations", [])
            if all_citations:
                lines.append("## 参考文献\n")
                for i, citation in enumerate(all_citations, 1):
                    lines.append(f"[^{i}^] {citation.get('source', '')}")
        
        # 保存文件
        content = '\n'.join(lines)
        file_name = f"投标文件_{request.tender_id}_{datetime.now().strftime('%Y%m%d')}.md"
        file_path = f"{self.storage_path}/{file_name}"
        
        import os
        os.makedirs(self.storage_path, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return ExportResult(
            file_path=file_path,
            file_name=file_name,
            format=ExportFormat.MARKDOWN,
            size=os.path.getsize(file_path)
        )


# 全局实例
_export_service: Optional[ExportService] = None


def get_export_service(storage_path: str = "./exports") -> ExportService:
    """获取导出服务"""
    global _export_service
    
    if _export_service is None:
        _export_service = ExportService(storage_path=storage_path)
    
    return _export_service


# 添加枚举定义
from enum import Enum
