"""
招标文件解析引擎
深度解析招标文件，提取关键信息
"""

import re
import json
import logging
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class SectionType(str, Enum):
    """章节类型"""
    TITLE = "title"
    REQUIREMENT = "requirement"
    SCORING = "scoring"
    SCHEDULE = "schedule"
    QUALIFICATION = "qualification"
    CONTACT = "contact"
    OTHER = "other"


class RequirementLevel(str, Enum):
    """需求级别"""
    MANDATORY = "mandatory"  # 必须响应
    IMPORTANT = "important"  # 重要
    OPTIONAL = "optional"  # 可选


class TenderRequirement(BaseModel):
    """招标要求"""
    id: str
    section: str
    content: str
    level: str  # mandatory, important, optional
    page_number: Optional[int] = None
    reference: Optional[str] = None  # 原文引用


class ScoringCriterion(BaseModel):
    """评分标准"""
    id: str
    category: str  # 技术, 商务, 价格
    item: str
    weight: float  # 权重
    score_range: str  # 分数范围
    requirements: List[str] = Field(default_factory=list)
    page_number: Optional[int] = None


class ScheduleItem(BaseModel):
    """时间节点"""
    id: str
    event: str
    date: Optional[str] = None
    deadline: Optional[str] = None
    description: Optional[str] = None
    page_number: Optional[int] = None


class QualificationRequirement(BaseModel):
    """资质要求"""
    id: str
    type: str  # 资质类型
    name: str
    requirement: str
    level: Optional[str] = None
    page_number: Optional[int] = None


class DocumentStructure(BaseModel):
    """文档结构"""
    title: str
    level: int  # 标题层级
    page_number: Optional[int] = None
    children: List['DocumentStructure'] = Field(default_factory=list)


class TenderChecklistItem(BaseModel):
    """投标检查清单项"""
    id: str
    category: str
    item: str
    requirement: str
    is_met: bool = False
    notes: Optional[str] = None
    reference: Optional[str] = None


class TenderAnalysisResult(BaseModel):
    """招标文件分析结果"""
    tender_id: str
    structure: List[DocumentStructure] = Field(default_factory=list)
    requirements: List[TenderRequirement] = Field(default_factory=list)
    scoring_criteria: List[ScoringCriterion] = Field(default_factory=list)
    schedule: List[ScheduleItem] = Field(default_factory=list)
    qualifications: List[QualificationRequirement] = Field(default_factory=list)
    checklist: List[TenderChecklistItem] = Field(default_factory=list)
    raw_sections: Dict[str, str] = Field(default_factory=dict)
    summary: Dict[str, Any] = Field(default_factory=dict)


class TenderParser:
    """招标文件解析器"""
    
    def __init__(self, llm_client=None, model: str = "gpt-4o-mini"):
        self.llm_client = llm_client
        self.model = model
        self._requirement_patterns = [
            r'[\*★]+(.+?)(?=\*|$)',  # *号条款
            r'(?:必须|应当|需要)(.+?)(?:的|。)',  # 必须条款
            r'(?:响应|满足|符合)(.+?)(?:要求|条件)',  # 响应要求
        ]
        self._scoring_patterns = [
            r'(?:技术|商务|价格)评分[:：](.+?)(?=\n|$)',
            r'(\d+\.\d+)[%％]\s*(?:权重|分值)',
            r'评分标准[:：](.+?)(?=\n|$)',
        ]
        self._schedule_patterns = [
            r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[^时分]*)',
            r'(?:截至|截止|递交|提交|发售|澄清)(?:时间|日期)[:：]*(.+?)(?=\n|$)',
        ]
    
    async def parse(
        self,
        tender_id: str,
        documents: List[Dict[str, Any]],
        use_llm: bool = True
    ) -> TenderAnalysisResult:
        """解析招标文件 - 主要依赖LLM"""
        result = TenderAnalysisResult(tender_id=tender_id)
        
        # 合并所有文档的文本
        combined_text = "\n\n".join([
            doc.get("extracted_text", "") for doc in documents
        ])
        
        # 如果有LLM客户端，直接使用LLM进行分析
        if use_llm and self.llm_client:
            try:
                logger.info("开始LLM分析...")
                result = await self._llm_analyze(tender_id, documents)
                logger.info("LLM分析完成")
                # 生成检查清单和摘要
                result.checklist = self.generate_checklist(result)
                result.summary = self._generate_summary(result)
                return result
            except Exception as e:
                logger.error(f"LLM分析失败: {e}")
                import traceback
                logger.error(f"详细错误: {traceback.format_exc()}")
                # 如果LLM失败，使用正则作为后备
        
        # 后备：使用正则提取
        for doc in documents:
            text = doc.get("extracted_text", "")
            page_count = doc.get("page_count", 1) or 1
            
            # 解析文档结构
            structure = self.parse_structure(text, page_count)
            result.structure.extend(structure)
            
            # 提取需求条款
            requirements = self.extract_requirements(text, page_count)
            result.requirements.extend(requirements)
            
            # 提取评分标准
            scoring = self.extract_scoring(text, page_count)
            result.scoring_criteria.extend(scoring)
            
            # 提取时间节点
            schedule = self.extract_schedule(text, page_count)
            result.schedule.extend(schedule)
            
            # 提取资质要求
            qualifications = self.extract_qualifications(text, page_count)
            result.qualifications.extend(qualifications)
        
        # 生成检查清单
        result.checklist = self.generate_checklist(result)
        
        # 生成摘要
        result.summary = self._generate_summary(result)
        
        return result
    
    async def _llm_analyze(
        self,
        tender_id: str,
        documents: List[Dict[str, Any]]
    ) -> TenderAnalysisResult:
        """使用LLM进行完整的招标文件分析"""
        if not self.llm_client:
            raise ValueError("没有LLM客户端")
        
        # 合并文本，限制长度
        combined_text = ""
        for doc in documents:
            text = doc.get("extracted_text", "")
            if len(combined_text) + len(text) > 15000:
                break
            combined_text += text + "\n\n"
        
        # 构建详细的分析Prompt
        prompt = self._build_full_analysis_prompt(combined_text)
        
        # 调用LLM
        logger.info(f"使用模型: {self.model}")
        response = await self.llm_client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": """你是一个专业的招投标文档分析师。你需要从招标文件中提取以下关键信息：
1. 评分标准 - 技术评分、商务评分、价格评分的各项权重
2. 必须响应条款 - 投标文件中必须满足的条件
3. 时间节点 - 发售、澄清、投标、开标、评审等关键时间
4. 资质要求 - 需要具备的资质证书和资格条件
5. 文档结构 - 招标文件的主要章节
请严格按照JSON格式返回结果。"""},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=4000
        )
        
        # 解析LLM响应
        content = response.choices[0].message.content
        
        # 尝试提取JSON
        try:
            # 找到JSON开始和结束
            json_start = content.find('{')
            json_end = content.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                json_str = content[json_start:json_end]
                llm_result = json.loads(json_str)
            else:
                raise ValueError("无法解析JSON")
        except Exception as e:
            logger.error(f"解析LLM响应失败: {e}, content: {content[:500]}")
            raise
        
        # 构建结果
        result = TenderAnalysisResult(tender_id=tender_id)
        
        # 解析评分标准
        if "scoring_criteria" in llm_result:
            for idx, item in enumerate(llm_result["scoring_criteria"]):
                result.scoring_criteria.append(ScoringCriterion(
                    id=f"score_{idx}",
                    category=item.get("category", "综合"),
                    item=item.get("item", ""),
                    weight=float(item.get("weight", 0)),
                    score_range=item.get("score_range", f"0-{item.get('weight', 0)}"),
                    requirements=item.get("requirements", [])
                ))
        
        # 解析必须响应条款
        if "requirements" in llm_result:
            for idx, item in enumerate(llm_result["requirements"]):
                result.requirements.append(TenderRequirement(
                    id=f"req_{idx}",
                    section=item.get("section", "未知"),
                    content=item.get("content", ""),
                    level=item.get("level", "mandatory"),
                    page_number=item.get("page_number")
                ))
        
        # 解析时间节点
        if "schedule" in llm_result:
            for idx, item in enumerate(llm_result["schedule"]):
                result.schedule.append(ScheduleItem(
                    id=f"schedule_{idx}",
                    event=item.get("event", ""),
                    date=item.get("date"),
                    deadline=item.get("deadline"),
                    description=item.get("description")
                ))
        
        # 解析资质要求
        if "qualifications" in llm_result:
            for idx, item in enumerate(llm_result["qualifications"]):
                result.qualifications.append(QualificationRequirement(
                    id=f"qual_{idx}",
                    type=item.get("type", "资质"),
                    name=item.get("name", ""),
                    requirement=item.get("requirement", ""),
                    level=item.get("level")
                ))
        
        # 解析文档结构
        if "structure" in llm_result:
            for idx, item in enumerate(llm_result["structure"]):
                result.structure.append(DocumentStructure(
                    title=item.get("title", ""),
                    level=item.get("level", 1),
                    page_number=item.get("page_number")
                ))
        
        return result
    
    def _build_full_analysis_prompt(self, text: str) -> str:
        """构建完整的分析Prompt"""
        return f"""
请分析以下招标文件，提取关键信息。

招标文件内容：
{text}

请以JSON格式返回以下信息（必须是合法的JSON，不要有其他文字）：

{{
    "scoring_criteria": [
        {{"category": "技术/商务/价格", "item": "评分项名称", "weight": 30, "score_range": "0-30", "requirements": ["要求1", "要求2"]}}
    ],
    "requirements": [
        {{"section": "章节名称", "content": "具体条款内容", "level": "mandatory/important/optional", "page_number": 1}}
    ],
    "schedule": [
        {{"event": "事件名称", "date": "日期时间", "description": "描述"}}
    ],
    "qualifications": [
        {{"type": "资质类型", "name": "资质名称", "requirement": "具体要求", "level": "等级要求"}}
    ],
    "structure": [
        {{"title": "章节标题", "level": 1}}
    ]
}}

注意：
1. 评分标准要包含技术、商务、价格各部分的权重
2. 必须响应条款（mandatory）是指投标必须满足的关键条件
3. 时间节点包括：招标文件发售、澄清答疑、投标截止、开标时间、评标时间、中标公示等
4. 资质要求包括：营业执照、资质证书、认证证书等
5. 如果某项没有内容，返回空数组 []
"""
    
    def parse_structure(self, text: str, page_count: int = 1) -> List[DocumentStructure]:
        """解析文档结构（标题层级）"""
        structure = []
        
        # 匹配标题模式：第X章、 X.X、 （一）等
        title_patterns = [
            r'^(第[一二三四五六七八九十\d]+[章节卷篇])\s+(.+)$',
            r'^(\d+\.\d+)\s+(.+)$',
            r'^(\d+)\s+(.+)$',
            r'^（(一|二|三|四|五|六|七|八|九|十)）\s+(.+)$',
        ]
        
        lines = text.split('\n')
        for line_idx, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            
            for pattern in title_patterns:
                match = re.match(pattern, line, re.MULTILINE)
                if match:
                    level = self._get_title_level(match.group(1))
                    structure.append(DocumentStructure(
                        title=line,
                        level=level,
                        page_number=self._estimate_page(line_idx, len(lines), page_count)
                    ))
                    break
        
        return structure
    
    def _get_title_level(self, title_prefix: str) -> int:
        """根据标题前缀判断层级"""
        if '章' in title_prefix or '篇' in title_prefix or '卷' in title_prefix:
            return 1
        elif re.match(r'^\d+\.\d+', title_prefix):
            return int(title_prefix.split('.')[0]) + 1
        elif re.match(r'^第[一二三四五六七八九十]+', title_prefix):
            return 2
        elif re.match(r'^（[一二三四五六七八九十]+）', title_prefix):
            return 3
        return 4
    
    def _estimate_page(self, line_index: int, total_lines: int, page_count: int) -> int:
        """估算行所在的页码"""
        if total_lines == 0:
            return 1
        if page_count is None:
            page_count = 1
        lines_per_page = total_lines / max(page_count, 1)
        return min(int(line_index / lines_per_page) + 1, page_count)
    
    def extract_requirements(self, text: str, page_count: int = 1) -> List[TenderRequirement]:
        """提取所有必须响应条款"""
        requirements = []
        req_id = 0
        
        # 匹配*号或★号开头的条款
        for match in re.finditer(r'[\*★]+(.+?)(?=\n|$)', text):
            content = match.group(1).strip()
            if len(content) > 5:  # 过滤太短的匹配
                requirements.append(TenderRequirement(
                    id=f"req_{req_id}",
                    section=self._find_section_header(text, match.start()),
                    content=content,
                    level=RequirementLevel.MANDATORY.value,
                    page_number=self._estimate_page(
                        text[:match.start()].count('\n'),
                        text.count('\n'),
                        page_count
                    )
                ))
                req_id += 1
        
        # 匹配"必须"、"应当"等关键词
        mandatory_keywords = [
            r'必须(?:\s+)?(.+?)(?=[。；\n])',
            r'应当(?:\s+)?(.+?)(?=[。；\n])',
            r'严禁(?:\s+)?(.+?)(?=[。；\n])',
            r'不得(?:\s+)?(.+?)(?=[。；\n])',
        ]
        
        for pattern in mandatory_keywords:
            for match in re.finditer(pattern, text):
                content = match.group(1).strip()
                if len(content) > 5 and content not in [r.content for r in requirements]:
                    requirements.append(TenderRequirement(
                        id=f"req_{req_id}",
                        section=self._find_section_header(text, match.start()),
                        content=content,
                        level=RequirementLevel.MANDATORY.value,
                        page_number=self._estimate_page(
                            text[:match.start()].count('\n'),
                            text.count('\n'),
                            page_count
                        )
                    ))
                    req_id += 1
        
        return requirements
    
    def _find_section_header(self, text: str, position: int) -> str:
        """查找当前位置所属的章节标题"""
        before_text = text[:position]
        lines = before_text.split('\n')
        
        # 向前查找最近的标题
        for line in reversed(lines[-20:]):  # 最多查看前20行
            if re.match(r'^(第[一二三四五六七八九十\d]+[章节卷篇]|[（(][一二三四五六七八九十]+[）)]|\d+\.)', line.strip()):
                return line.strip()
        
        return "未知章节"
    
    def extract_scoring(self, text: str, page_count: int = 1) -> List[ScoringCriterion]:
        """提取评分标准"""
        scoring = []
        scoring_id = 0
        
        # 查找评分章节
        scoring_sections = re.split(
            r'(?:评分|评标|评分标准|评标办法)[:：]?',
            text,
            flags=re.IGNORECASE
        )
        
        if len(scoring_sections) > 1:
            scoring_text = scoring_sections[1]
            
            # 提取技术评分
            tech_pattern = r'(?:技术|技术方案|技术响应)(?:\s*)[:：]?\s*([\s\S]*?)(?:商务|价格|$)'
            for match in re.finditer(tech_pattern, scoring_text, re.IGNORECASE):
                section_text = match.group(1)
                scoring.extend(
                    self._parse_scoring_items(section_text, "技术", scoring_id)
                )
            
            # 提取商务评分
            business_pattern = r'(?:商务|商务评分|商务响应)(?:\s*)[:：]?\s*([\s\S]*?)(?:技术|价格|$)'
            for match in re.finditer(business_pattern, scoring_text, re.IGNORECASE):
                section_text = match.group(1)
                scoring.extend(
                    self._parse_scoring_items(section_text, "商务", len(scoring))
                )
        
        # 使用正则匹配通用评分标准
        weight_pattern = r'(\d+(?:\.\d+)?)\s*%?\s*(?:权重|分值|得分).*?[:：]\s*(.+?)(?=\n\d+|$)'
        for match in re.finditer(weight_pattern, text):
            weight = float(match.group(1))
            item = match.group(2).strip()
            
            if len(item) > 3:
                scoring.append(ScoringCriterion(
                    id=f"score_{scoring_id}",
                    category="综合",
                    item=item,
                    weight=weight,
                    score_range=f"0-{weight}",
                    page_number=self._estimate_page(
                        text[:match.start()].count('\n'),
                        text.count('\n'),
                        page_count
                    )
                ))
                scoring_id += 1
        
        return scoring
    
    def _parse_scoring_items(self, text: str, category: str, start_id: int) -> List[ScoringCriterion]:
        """解析评分项"""
        items = []
        
        # 匹配形如 "1. XXX ... 分值 XX%" 的格式
        pattern = r'(\d+)[.、](.+?)(?:\s+|分值|权重)\s*(\d+(?:\.\d+)?)\s*%?'
        
        for match in re.finditer(pattern, text):
            item_id = f"score_{start_id + len(items)}"
            score = float(match.group(3))
            
            items.append(ScoringCriterion(
                id=item_id,
                category=category,
                item=match.group(2).strip(),
                weight=score,
                score_range=f"0-{score}",
                requirements=[]
            ))
        
        return items
    
    def extract_schedule(self, text: str, page_count: int = 1) -> List[ScheduleItem]:
        """提取时间节点"""
        schedule = []
        schedule_id = 0
        
        # 日期时间模式
        date_patterns = [
            r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}(?:日|号)?(?:\s*\d{1,2}[时:]\d{1,2}(?:\d{1,2}分?)?)?)',
            r'(\d{1,2}[-/月]\d{1,2}(?:日|号)?(?:\s*\d{1,2}[时:]\d{1,2}(?:\d{1,2}分?)?)?)',
        ]
        
        # 关键事件关键词
        event_keywords = [
            (r'发售|获取|购买', '招标文件发售'),
            (r'澄清|疑问|答疑', '澄清答疑截止'),
            (r'递交|提交|投标', '投标文件递交截止'),
            (r'开标|开启|解密', '开标时间'),
            (r'评审|评标|审查', '评标时间'),
            (r'结果|中标|成交', '结果公告'),
        ]
        
        for keyword, event_name in event_keywords:
            for match in re.finditer(keyword, text, re.IGNORECASE):
                context_start = max(0, match.start() - 50)
                context_end = min(len(text), match.end() + 100)
                context = text[context_start:context_end]
                
                # 在上下文中查找日期
                date_match = None
                for pattern in date_patterns:
                    date_match = re.search(pattern, context)
                    if date_match:
                        break
                
                schedule.append(ScheduleItem(
                    id=f"schedule_{schedule_id}",
                    event=event_name,
                    date=date_match.group(1) if date_match else None,
                    description=context.strip(),
                    page_number=self._estimate_page(
                        text[:match.start()].count('\n'),
                        text.count('\n'),
                        page_count
                    )
                ))
                schedule_id += 1
        
        return schedule
    
    def extract_qualifications(self, text: str, page_count: int = 1) -> List[QualificationRequirement]:
        """提取资质要求"""
        qualifications = []
        qual_id = 0
        
        # 资质关键词
        qual_keywords = [
            (r'资质[:：](.+?)(?=[。；\n]|$)', '资质'),
            (r'证书[:：](.+?)(?=[。；\n]|$)', '证书'),
            (r'许可证[:：](.+?)(?=[。；\n]|$)', '许可证'),
            (r'认证[:：](.+?)(?=[。；\n]|$)', '认证'),
        ]
        
        # 查找资质章节
        qual_section_pattern = r'(?:资质|资格|要求)[:：]?\s*([\s\S]*?)(?:评分|投标|$)'
        qual_section_match = re.search(qual_section_pattern, text, re.IGNORECASE)
        
        if qual_section_match:
            section_text = qual_section_match.group(1)
            
            for pattern, qual_type in qual_keywords:
                for match in re.finditer(pattern, section_text):
                    content = match.group(1).strip()
                    if len(content) > 3:
                        qualifications.append(QualificationRequirement(
                            id=f"qual_{qual_id}",
                            type=qual_type,
                            name=content,
                            requirement=content,
                            page_number=self._estimate_page(
                                text[:qual_section_match.start() + match.start()].count('\n'),
                                text.count('\n'),
                                page_count
                            )
                        ))
                        qual_id += 1
        
        return qualifications
    
    def generate_checklist(self, result: TenderAnalysisResult) -> List[TenderChecklistItem]:
        """生成投标检查清单"""
        checklist = []
        item_id = 0
        
        # 从需求生成检查项
        for req in result.requirements:
            if req.level == RequirementLevel.MANDATORY.value:
                checklist.append(TenderChecklistItem(
                    id=f"check_{item_id}",
                    category="必须响应条款",
                    item=req.content[:100],
                    requirement=req.content,
                    reference=f"{req.section} (第{req.page_number}页)" if req.page_number else req.section
                ))
                item_id += 1
        
        # 从资质要求生成检查项
        for qual in result.qualifications:
            checklist.append(TenderChecklistItem(
                id=f"check_{item_id}",
                category="资质要求",
                item=qual.name,
                requirement=qual.requirement,
                reference=f"第{qual.page_number}页" if qual.page_number else None
            ))
            item_id += 1
        
        # 从评分标准生成检查项
        for score in result.scoring_criteria:
            checklist.append(TenderChecklistItem(
                id=f"check_{item_id}",
                category=f"评分项-{score.category}",
                item=score.item,
                requirement=f"需满足评分要求 (权重{score.weight}%)",
                reference=None
            ))
            item_id += 1
        
        return checklist
    
    def _generate_summary(self, result: TenderAnalysisResult) -> Dict[str, Any]:
        """生成分析摘要"""
        return {
            "total_requirements": len(result.requirements),
            "mandatory_requirements": len([r for r in result.requirements if r.level == "mandatory"]),
            "total_scoring_items": len(result.scoring_criteria),
            "technical_score_weight": sum(s.weight for s in result.scoring_criteria if s.category == "技术"),
            "business_score_weight": sum(s.weight for s in result.scoring_criteria if s.category == "商务"),
            "total_schedule_items": len(result.schedule),
            "total_qualifications": len(result.qualifications),
            "checklist_items": len(result.checklist),
        }
    
    async def _enhance_with_llm(
        self,
        result: TenderAnalysisResult,
        documents: List[Dict[str, Any]]
    ) -> TenderAnalysisResult:
        """使用LLM增强解析结果"""
        if not self.llm_client:
            return result
        
        try:
            # 提取关键文本用于LLM分析
            combined_text = "\n\n".join([
                doc.get("extracted_text", "")[:5000]  # 限制长度
                for doc in documents
            ])
            
            # 构建Prompt
            prompt = self._build_extraction_prompt(combined_text)
            
            # 调用LLM
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是一个专业的招投标分析师，擅长从招标文件中提取关键信息。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            # 解析LLM响应
            llm_result = json.loads(response.choices[0].message.content)
            
            # 合并结果
            if "scoring_criteria" in llm_result:
                result.scoring_criteria = [
                    ScoringCriterion(**item) for item in llm_result["scoring_criteria"]
                ]
            
            if "requirements" in llm_result:
                result.requirements = [
                    TenderRequirement(**item) for item in llm_result["requirements"]
                ]
            
        except Exception as e:
            logger.error(f"LLM enhancement failed: {e}")
        
        return result
    
    def _build_extraction_prompt(self, text: str) -> str:
        """构建提取Prompt"""
        return f"""
请从以下招标文件中提取关键信息，以JSON格式返回：

招标文件内容：
{text[:8000]}

请提取以下信息：
1. 评分标准 (scoring_criteria): 包含category(技术/商务), item(评分项), weight(权重), score_range(分数范围)
2. 必须响应条款 (requirements): 包含content(内容), level(mandatory/important/optional)
3. 资质要求 (qualifications): 包含type(类型), name(名称), requirement(要求)

请返回以下JSON格式：
{{
    "scoring_criteria": [
        {{"id": "score_1", "category": "技术", "item": "...", "weight": 30, "score_range": "0-30", "requirements": []}}
    ],
    "requirements": [
        {{"id": "req_1", "section": "第一章", "content": "...", "level": "mandatory"}}
    ],
    "qualifications": [
        {{"id": "qual_1", "type": "资质", "name": "...", "requirement": "..."}}
    ]
}}
"""


# 全局实例
_tender_parser: Optional[TenderParser] = None


def get_tender_parser(llm_client=None, model: str = "gpt-4o-mini") -> TenderParser:
    """获取招标文件解析器"""
    global _tender_parser
    
    # 每次都创建新实例以使用不同的模型
    return TenderParser(llm_client=llm_client, model=model)
