/**
 * 投标文件辅助编写工具 - 共享类型定义
 * 包含所有业务实体的类型定义，供前端、后端、共享包使用
 */

// ==================== 枚举类型 ====================

/** 招标项目状态 */
export enum TenderStatus {
  DRAFT = 'draft',           // 草稿
  PUBLISHED = 'published',  // 已发布
  IN_PROGRESS = 'in_progress', // 进行中
  CLOSED = 'closed',         // 已关闭
  ARCHIVED = 'archived'     // 已归档
}

/** 投标章节状态 */
export enum BidSectionStatus {
  DRAFT = 'draft',          // 草稿
  GENERATING = 'generating', // 生成中
  COMPLETED = 'completed',  // 完成
  REJECTED = 'rejected'     // 已拒绝
}

/** 知识库条目类型 */
export enum KnowledgeType {
  DOCUMENT = 'document',    // 文档
  FAQ = 'faq',              // 常见问题
  TEMPLATE = 'template',    // 模板
  CASE = 'case',            // 案例
  POLICY = 'policy'         // 政策
}

/** 知识库条目状态 */
export enum KnowledgeStatus {
  PENDING = 'pending',      // 待处理
  PROCESSING = 'processing', // 处理中
  ACTIVE = 'active',        // 活跃
  INACTIVE = 'inactive'     // 停用
}

/** 文档解析状态 */
export enum DocumentStatus {
  PENDING = 'pending',       // 待处理
  PROCESSING = 'processing', // 处理中
  COMPLETED = 'completed',  // 完成
  FAILED = 'failed'         // 失败
}

/** 文档类型 */
export enum DocumentType {
  PDF = 'pdf',
  WORD = 'word',
  EXCEL = 'excel',
  POWERPOINT = 'powerpoint',
  IMAGE = 'image',
  TEXT = 'text'
}

/** 聊天消息角色 */
export enum ChatRole {
  USER = 'user',
  ASSISTANT = 'assistant',
  SYSTEM = 'system'
}

/** AI模型提供商 */
export enum AIProvider {
  OPENAI = 'openai',
  DEEPSEEK = 'deepseek',
  KIMI = 'kimi'
}

// ==================== 基础类型 ====================

/** 通用分页请求 */
export interface PaginationRequest {
  page: number;
  pageSize: number;
}

/** 通用分页响应 */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

/** 通用API响应 */
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

// ==================== 用户相关类型 ====================

/** 用户信息 */
export interface User {
  id: string;
  email: string;
  name: string;
  avatar?: string;
  role: 'admin' | 'user';
  createdAt: string;
  updatedAt: string;
}

// ==================== 招标项目相关类型 ====================

/** 招标文件 */
export interface TenderDocument {
  id: string;
  tenderId: string;
  title: string;
  fileName: string;
  filePath: string;
  fileSize: number;
  documentType: DocumentType;
  status: DocumentStatus;
  pageCount?: number;
  extractedText?: string;
  metadata?: Record<string, unknown>;
  uploadedBy: string;
  uploadedAt: string;
  processedAt?: string;
}

/** 招标项目 */
export interface Tender {
  id: string;
  title: string;
  projectName: string;
  projectNumber?: string;
  description: string;
  budget?: number;
  deadline?: string;
  status: TenderStatus;
  documents: TenderDocument[];
  tags: string[];
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

/** 招标项目创建请求 */
export interface CreateTenderRequest {
  title: string;
  projectName: string;
  projectNumber?: string;
  description: string;
  budget?: number;
  deadline?: string;
  tags?: string[];
}

/** 招标项目更新请求 */
export interface UpdateTenderRequest {
  title?: string;
  projectName?: string;
  projectNumber?: string;
  description?: string;
  budget?: number;
  deadline?: string;
  status?: TenderStatus;
  tags?: string[];
}

// ==================== 投标章节相关类型 ====================

/** 投标章节 */
export interface BidSection {
  id: string;
  tenderId: string;
  title: string;
  content: string;
  status: BidSectionStatus;
  order: number;
  parentId?: string;
  children?: BidSection[];
  citations: Citation[];
  generatedBy?: string;
  generatedAt?: string;
  createdAt: string;
  updatedAt: string;
}

/** 投标章节创建请求 */
export interface CreateBidSectionRequest {
  tenderId: string;
  title: string;
  order: number;
  parentId?: string;
}

/** 投标章节生成请求 */
export interface GenerateBidSectionRequest {
  sectionId: string;
  prompt?: string;
  context?: string;
}

// ==================== 知识库相关类型 ====================

/** 知识库条目 */
export interface KnowledgeItem {
  id: string;
  title: string;
  content: string;
  summary?: string;
  type: KnowledgeType;
  status: KnowledgeStatus;
  tags: string[];
  filePath?: string;
  metadata?: Record<string, unknown>;
  vectorId?: string;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

/** 知识库创建请求 */
export interface CreateKnowledgeRequest {
  title: string;
  content: string;
  summary?: string;
  type: KnowledgeType;
  tags?: string[];
}

/** 知识库更新请求 */
export interface UpdateKnowledgeRequest {
  title?: string;
  content?: string;
  summary?: string;
  type?: KnowledgeType;
  status?: KnowledgeStatus;
  tags?: string[];
}

/** 知识库搜索结果 */
export interface KnowledgeSearchResult {
  item: KnowledgeItem;
  score: number;
  highlights?: string[];
}

// ==================== 聊天对话相关类型 ====================

/** 聊天消息 */
export interface ChatMessage {
  id: string;
  conversationId: string;
  role: ChatRole;
  content: string;
  citations?: Citation[];
  createdAt: string;
}

/** 对话会话 */
export interface Conversation {
  id: string;
  tenderId: string;
  title: string;
  messages: ChatMessage[];
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

/** 发送聊天消息请求 */
export interface SendMessageRequest {
  conversationId: string;
  content: string;
}

/** 创建对话请求 */
export interface CreateConversationRequest {
  tenderId: string;
  title: string;
}

/** 聊天响应 */
export interface ChatResponse {
  message: ChatMessage;
  citations: Citation[];
}

// ==================== 引用溯源相关类型 ====================

/** 引用溯源 */
export interface Citation {
  id: string;
  sourceType: 'knowledge' | 'tender' | 'template';
  sourceId: string;
  sourceTitle: string;
  sourceContent: string;
  pageNumber?: number;
  lineNumber?: number;
  relevanceScore: number;
  excerpt: string;
}

// ==================== 模板相关类型 ====================

/** 投标文件模板 */
export interface BidTemplate {
  id: string;
  name: string;
  description: string;
  category: string;
  content: string;
  sections: TemplateSection[];
  variables: TemplateVariable[];
  isPublic: boolean;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

/** 模板章节 */
export interface TemplateSection {
  id: string;
  title: string;
  description?: string;
  order: number;
  content?: string;
  isRequired: boolean;
  children?: TemplateSection[];
}

/** 模板变量 */
export interface TemplateVariable {
  name: string;
  type: 'text' | 'number' | 'date' | 'select';
  label: string;
  description?: string;
  defaultValue?: string;
  options?: string[];
  required: boolean;
}

// ==================== 文档上传相关类型 ====================

/** 上传文件信息 */
export interface UploadedFile {
  id: string;
  fileName: string;
  fileSize: number;
  fileType: string;
  filePath: string;
  uploadedBy: string;
  uploadedAt: string;
}

/** 文件上传请求 */
export interface UploadRequest {
  fileName: string;
  fileSize: number;
  fileType: string;
  category: 'tender' | 'knowledge' | 'template' | 'bid';
}

/** 文档解析结果 */
export interface ParsedDocument {
  id: string;
  fileId: string;
  text: string;
  pages: DocumentPage[];
  metadata: Record<string, unknown>;
  status: DocumentStatus;
  error?: string;
}

/** 文档页面 */
export interface DocumentPage {
  pageNumber: number;
  text: string;
  width: number;
  height: number;
  images?: string[];
}

// ==================== 统计和仪表盘相关类型 ====================

/** 项目统计 */
export interface ProjectStats {
  totalTenders: number;
  activeTenders: number;
  completedBids: number;
  totalKnowledgeItems: number;
  recentActivities: Activity[];
}

/** 用户活动 */
export interface Activity {
  id: string;
  type: 'tender_created' | 'bid_generated' | 'knowledge_added' | 'document_uploaded';
  description: string;
  userId: string;
  userName: string;
  createdAt: string;
}

// ==================== 系统配置相关类型 ====================

/** AI模型配置 */
export interface AIConfig {
  provider: AIProvider;
  model: string;
  apiKey: string;
  baseUrl?: string;
  temperature?: number;
  maxTokens?: number;
}

/** 系统配置 */
export interface SystemConfig {
  aiConfig: AIConfig;
  storageConfig: StorageConfig;
  vectorStoreConfig: VectorStoreConfig;
}

/** 存储配置 */
export interface StorageConfig {
  type: 'local' | 'minio';
  endpoint?: string;
  bucket: string;
  accessKey?: string;
  secretKey?: string;
  basePath: string;
}

/** 向量存储配置 */
export interface VectorStoreConfig {
  type: 'chroma' | 'qdrant' | 'milvus';
  persistDirectory?: string;
  collectionName: string;
}
