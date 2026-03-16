"""
投标内容生成引擎
智能生成投标文件内容
"""

import json
import logging
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class GenerationType(str, Enum):
    """生成类型"""
    SECTION = "section"  # 章节内容
    RESPONSE_TABLE = "response_table"  # 点对点应答
    COMPANY_PROFILE = "company_profile"  # 公司简介
    TECHNICAL_SCHEME = "technical_scheme"  # 技术方案
    CHECKLIST = "checklist"  # 检查清单


class GenerationStatus(str, Enum):
    """生成状态"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class GeneratedContent(BaseModel):
    """生成的内容"""
    content_id: str
    content_type: GenerationType
    title: str
    content: str
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    references: List[str] = Field(default_factory=list)
    status: GenerationStatus = GenerationStatus.PENDING
    version: int = 1
    parent_version: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BidSection(BaseModel):
    """投标章节"""
    section_id: str
    tender_id: str
    title: str
    content: Optional[str] = None
    order: int = 0
    parent_id: Optional[str] = None
    generated_content: Optional[GeneratedContent] = None
    citations: List[Dict[str, Any]] = Field(default_factory=list)


class ResponseTableItem(BaseModel):
    """应答表项"""
    requirement: str
    response: str
    reference: Optional[str] = None
    page_number: Optional[int] = None


class GenerationRequest(BaseModel):
    """生成请求"""
    type: GenerationType
    tender_id: str
    title: str
    requirements: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    template_id: Optional[str] = None


class BidGenerator:
    """投标内容生成器"""
    
    def __init__(
        self,
        llm_client=None,
        rag_service=None,
        knowledge_service=None
    ):
        self.llm_client = llm_client
        self.rag_service = rag_service
        self.knowledge_service = knowledge_service
        self._content_versions: Dict[str, List[GeneratedContent]] = {}
    
    async def generate(
        self,
        request: GenerationRequest,
        user_id: Optional[str] = None
    ) -> GeneratedContent:
        """生成投标内容"""
        
        # 根据类型选择生成方法
        if request.type == GenerationType.SECTION:
            return await self.generate_section(
                tender_id=request.tender_id,
                title=request.title,
                requirements=request.requirements,
                context=request.context
            )
        elif request.type == GenerationType.RESPONSE_TABLE:
            return await self.generate_response_table(
                tender_id=request.tender_id,
                requirements=request.requirements,
                context=request.context
            )
        elif request.type == GenerationType.TECHNICAL_SCHEME:
            return await self.generate_technical_scheme(
                tender_id=request.tender_id,
                title=request.title,
                context=request.context
            )
        elif request.type == GenerationType.COMPANY_PROFILE:
            return await self.generate_company_profile(
                context=request.context
            )
        elif request.type == GenerationType.CHECKLIST:
            return await self.generate_checklist(
                tender_id=request.tender_id
            )
        
        raise ValueError(f"Unknown generation type: {request.type}")
    
    async def generate_section(
        self,
        tender_id: str,
        title: str,
        requirements: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> GeneratedContent:
        """生成特定章节内容"""
        
        # 1. 检索相关知识库内容
        context_text = ""
        citations = []
        
        if self.rag_service:
            search_results = await self.rag_service.search(
                query=f"{title} {requirements or ''}",
                top_k=5
            )
            
            for result in search_results:
                context_text += f"\n\n{result.get('content', '')}"
                citations.append({
                    "source": result.get("metadata", {}).get("source_file", "知识库"),
                    "page": result.get("metadata", {}).get("page_number"),
                    "content": result.get("content", "")[:200]
                })
        
        # 2. 构建Prompt
        prompt = self._build_section_prompt(
            title=title,
            requirements=requirements,
            context=context_text,
            context_data=context or {}
        )
        
        # 3. 调用LLM生成
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=4000
            )
            
            content = response.choices[0].message.content
            
            # 4. 后处理
            content = self._post_process_content(content)
            
            # 5. 创建版本记录
            content_id = f"section_{tender_id}_{datetime.utcnow().timestamp()}"
            generated = GeneratedContent(
                content_id=content_id,
                content_type=GenerationType.SECTION,
                title=title,
                content=content,
                citations=citations,
                status=GenerationStatus.COMPLETED
            )
            
            # 保存版本
            self._save_version(content_id, generated)
            
            return generated
            
        except Exception as e:
            logger.error(f"Failed to generate section: {e}")
            raise
    
    async def generate_response_table(
        self,
        tender_id: str,
        requirements: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> GeneratedContent:
        """生成点对点应答表"""
        
        # 1. 获取招标文件的要求
        tender_requirements = []
        if context and "requirements" in context:
            tender_requirements = context["requirements"]
        
        # 2. 检索公司相关资质和案例
        company_info = ""
        if self.rag_service:
            results = await self.rag_service.search(
                query="公司资质 案例 证书",
                top_k=3
            )
            company_info = "\n".join([r.get("content", "")[:300] for r in results])
        
        # 3. 构建Prompt
        prompt = self._build_response_table_prompt(
            requirements=tender_requirements,
            company_info=company_info
        )
        
        # 4. 调用LLM生成
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是一个专业的投标工程师，擅长编写点对点应答表。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=4000
            )
            
            content = response.choices[0].message.content
            
            # 5. 解析为结构化数据
            response_items = self._parse_response_table(content)
            
            # 6. 转为Markdown表格
            table_content = self._format_response_table(response_items)
            
            content_id = f"response_{tender_id}_{datetime.utcnow().timestamp()}"
            generated = GeneratedContent(
                content_id=content_id,
                content_type=GenerationType.RESPONSE_TABLE,
                title="点对点应答表",
                content=table_content,
                status=GenerationStatus.COMPLETED,
                metadata={"items": response_items}
            )
            
            self._save_version(content_id, generated)
            
            return generated
            
        except Exception as e:
            logger.error(f"Failed to generate response table: {e}")
            raise
    
    async def generate_technical_scheme(
        self,
        tender_id: str,
        title: str,
        context: Optional[Dict[str, Any]] = None
    ) -> GeneratedContent:
        """生成技术方案"""
        
        # 1. 获取招标要求
        tender_requirements = context.get("requirements", "") if context else ""
        
        # 2. 检索类似项目案例
        similar_cases = ""
        citations = []
        
        if self.rag_service:
            results = await self.rag_service.search(
                query=f"技术方案 {title}",
                top_k=5
            )
            similar_cases = "\n\n".join([r.get("content", "") for r in results])
            
            for r in results:
                citations.append({
                    "source": r.get("metadata", {}).get("source_file", "知识库"),
                    "content": r.get("content", "")[:200]
                })
        
        # 3. 构建Prompt
        prompt = self._build_technical_scheme_prompt(
            title=title,
            requirements=tender_requirements,
            similar_cases=similar_cases
        )
        
        # 4. 调用LLM生成
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": self._get_technical_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=6000
            )
            
            content = response.choices[0].message.content
            content = self._post_process_content(content)
            
            content_id = f"scheme_{tender_id}_{datetime.utcnow().timestamp()}"
            generated = GeneratedContent(
                content_id=content_id,
                content_type=GenerationType.TECHNICAL_SCHEME,
                title=title,
                content=content,
                citations=citations,
                status=GenerationStatus.COMPLETED
            )
            
            self._save_version(content_id, generated)
            
            return generated
            
        except Exception as e:
            logger.error(f"Failed to generate technical scheme: {e}")
            raise
    
    async def generate_company_profile(
        self,
        context: Optional[Dict[str, Any]] = None
    ) -> GeneratedContent:
        """生成公司简介"""
        
        # 1. 检索公司信息
        company_info = ""
        
        if self.rag_service:
            results = await self.rag_service.search(
                query="公司介绍 资质 证书 案例",
                top_k=5
            )
            company_info = "\n\n".join([r.get("content", "") for r in results])
        
        # 2. 构建Prompt
        prompt = self._build_company_profile_prompt(company_info)
        
        # 3. 调用LLM生成
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是一个专业的投标文案专家，擅长编写公司简介。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            content = response.choices[0].message.content
            
            content_id = f"profile_{datetime.utcnow().timestamp()}"
            generated = GeneratedContent(
                content_id=content_id,
                content_type=GenerationType.COMPANY_PROFILE,
                title="公司简介",
                content=content,
                status=GenerationStatus.COMPLETED
            )
            
            self._save_version(content_id, generated)
            
            return generated
            
        except Exception as e:
            logger.error(f"Failed to generate company profile: {e}")
            raise
    
    async def generate_checklist(
        self,
        tender_id: str
    ) -> GeneratedContent:
        """生成投标检查清单"""
        
        # 这里应该从TenderParser获取分析结果
        # 简化实现
        
        checklist_items = [
            "□ 营业执照复印件",
            "□ 资质证书复印件",
            "□ 法人授权委托书",
            "□ 投标保证金缴纳凭证",
            "□ 投标函",
            "□ 报价清单",
            "□ 技术方案",
            "□ 商务方案",
            "□ 资格声明函",
            "□ 其他资格证明文件"
        ]
        
        content = "# 投标检查清单\n\n" + "\n".join(checklist_items)
        
        content_id = f"checklist_{tender_id}_{datetime.utcnow().timestamp()}"
        generated = GeneratedContent(
            content_id=content_id,
            content_type=GenerationType.CHECKLIST,
            title="投标检查清单",
            content=content,
            status=GenerationStatus.COMPLETED
        )
        
        self._save_version(content_id, generated)
        
        return generated
    
    async def modify_content(
        self,
        content_id: str,
        modification: str,
        instruction: str
    ) -> GeneratedContent:
        """修改生成的内容"""
        
        # 获取历史版本
        history = self._content_versions.get(content_id, [])
        if not history:
            raise ValueError(f"Content {content_id} not found")
        
        latest = history[-1]
        
        # 构建修改Prompt
        prompt = f"""
请根据以下要求修改内容：

原始内容：
{latest.content}

修改要求：
{instruction}

修改类型：{modification}

请直接输出修改后的内容：
"""
        
        # 调用LLM
        try:
            response = await self.llm_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是一个专业的投标文案专家，负责修改和完善投标内容。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=4000
            )
            
            new_content = response.choices[0].message.content
            new_content = self._post_process_content(new_content)
            
            # 创建新版本
            new_version = GeneratedContent(
                content_id=content_id,
                content_type=latest.content_type,
                title=latest.title,
                content=new_content,
                citations=latest.citations,
                version=latest.version + 1,
                parent_version=latest.version,
                status=GenerationStatus.COMPLETED
            )
            
            # 保存版本
            self._save_version(content_id, new_version)
            
            return new_version
            
        except Exception as e:
            logger.error(f"Failed to modify content: {e}")
            raise
    
    def get_version_history(self, content_id: str) -> List[GeneratedContent]:
        """获取版本历史"""
        return self._content_versions.get(content_id, [])
    
    def get_version(self, content_id: str, version: int) -> Optional[GeneratedContent]:
        """获取指定版本"""
        history = self._content_versions.get(content_id, [])
        for v in reversed(history):
            if v.version == version:
                return v
        return None
    
    def _save_version(self, content_id: str, content: GeneratedContent):
        """保存版本"""
        if content_id not in self._content_versions:
            self._content_versions[content_id] = []
        self._content_versions[content_id].append(content)
    
    def _get_system_prompt(self) -> str:
        """获取系统Prompt"""
        return """你是一位专业的投标文件编写专家，擅长编写高质量的投标文档。

要求：
1. 内容专业、规范、完整
2. 严格按照招标要求响应
3. 条理清晰，层次分明
4. 使用规范的技术术语
5. 内容真实可信

请生成符合招投标规范的内容："""
    
    def _get_technical_prompt(self) -> str:
        """获取技术方案Prompt"""
        return """你是一位资深的工程技术专家，擅长编写技术方案。

技术方案要求：
1. 方案设计合理，技术路线先进
2. 充分响应招标技术要求
3. 实施计划详细可行
4. 质量保证措施完善
5. 包含必要的图表说明

请编写详细的技术方案："""
    
    def _build_section_prompt(
        self,
        title: str,
        requirements: Optional[str],
        context: str,
        context_data: Dict[str, Any]
    ) -> str:
        """构建章节生成Prompt"""
        prompt = f"""请根据以下信息生成投标文件章节：

# 章节标题
{title}

"""
        
        if requirements:
            prompt += f"""
# 招标要求
{requirements}

"""
        
        if context:
            prompt += f"""
# 参考资料
{context}

"""
        
        prompt += """
请生成符合招投标规范的专业内容。
"""
        
        return prompt
    
    def _build_response_table_prompt(
        self,
        requirements: List[Dict[str, Any]],
        company_info: str
    ) -> str:
        """构建应答表Prompt"""
        
        req_text = "\n".join([
            f"- {r.get('content', r)}"
            for r in requirements[:20]  # 限制数量
        ])
        
        prompt = f"""请生成点对点应答表，格式为Markdown表格：

# 招标要求
{req_text}

# 公司信息
{company_info}

请生成以下格式的表格：

| 序号 | 招标要求 | 我方响应 | 证明材料 |
|------|----------|----------|----------|
| 1 | 要求内容 | 响应内容 | 证书名称 |
"""
        
        return prompt
    
    def _build_technical_scheme_prompt(
        self,
        title: str,
        requirements: str,
        similar_cases: str
    ) -> str:
        """构建技术方案Prompt"""
        prompt = f"""请为以下项目编写详细的技术方案：

# 项目/章节名称
{title}

# 招标技术要求
{requirements}

# 类似项目案例参考
{similar_cases}

技术方案应包含：
1. 方案设计原则
2. 技术路线
3. 实施方案
4. 质量控制措施
5. 进度安排

请生成完整的技术方案：
"""
        
        return prompt
    
    def _build_company_profile_prompt(self, company_info: str) -> str:
        """构建公司简介Prompt"""
        prompt = f"""请根据以下公司信息生成公司简介：

{company_info}

公司简介要求：
1. 公司概况
2. 核心优势
3. 资质证书
4. 典型案例
5. 团队实力

请生成专业的公司简介：
"""
        
        return prompt
    
    def _post_process_content(self, content: str) -> str:
        """后处理生成内容"""
        # 移除多余空白
        content = content.strip()
        
        # 规范化标题
        lines = content.split('\n')
        processed_lines = []
        
        for line in lines:
            line = line.strip()
            if line:
                processed_lines.append(line)
        
        return '\n\n'.join(processed_lines)
    
    def _parse_response_table(self, content: str) -> List[ResponseTableItem]:
        """解析应答表内容"""
        items = []
        
        # 简单的表格解析
        lines = content.split('\n')
        for line in lines:
            if '|' in line:
                parts = [p.strip() for p in line.split('|')]
                if len(parts) >= 3 and parts[1] and parts[2]:
                    # 跳过表头
                    if '招标要求' in parts[1] or '我方响应' in parts[1]:
                        continue
                    
                    items.append(ResponseTableItem(
                        requirement=parts[1],
                        response=parts[2],
                        reference=parts[3] if len(parts) > 3 else None
                    ))
        
        return items
    
    def _format_response_table(self, items: List[ResponseTableItem]) -> str:
        """格式化应答表"""
        lines = ["| 序号 | 招标要求 | 我方响应 | 证明材料 |"]
        lines.append("|------|----------|----------|----------|")
        
        for i, item in enumerate(items, 1):
            lines.append(f"| {i} | {item.requirement} | {item.response} | {item.reference or '-'} |")
        
        return '\n'.join(lines)


# 全局实例
_bid_generator: Optional[BidGenerator] = None


def get_bid_generator(
    llm_client=None,
    rag_service=None,
    knowledge_service=None
) -> BidGenerator:
    """获取投标内容生成器"""
    global _bid_generator
    
    if _bid_generator is None:
        _bid_generator = BidGenerator(
            llm_client=llm_client,
            rag_service=rag_service,
            knowledge_service=knowledge_service
        )
    
    return _bid_generator
