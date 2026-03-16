/**
 * BidMaster AI RAG核心引擎
 * 提供向量存储、检索、生成等核心功能
 */

export { VectorStore, createDefaultEmbedder } from './vector_store';
export type { VectorStoreConfig, SearchResult, EmbeddingOptions } from './vector_store';

export { RAGRetriever } from './retriever';
export type { RetrievalOptions, RetrievedContext } from './retriever';

export { ContentGenerator, PromptBuilder } from './generator';
export type { GenerationConfig, GenerationPrompt, GeneratedContent } from './generator';

export { DocumentIndexer, TextChunker } from './indexer';
export type { ChunkOptions, IndexedDocument } from './indexer';

/**
 * RAG引擎主类
 * 整合向量存储、检索、生成功能
 */
import { VectorStore, VectorStoreConfig } from './vector_store';
import { RAGRetriever, RetrievalOptions, RetrievedContext } from './retriever';
import { ContentGenerator, GenerationConfig, GenerationPrompt, GeneratedContent, PromptBuilder } from './generator';
import { DocumentIndexer, ChunkOptions } from './indexer';

export interface RAGEngineConfig {
  vectorStore: VectorStoreConfig;
  generation: GenerationConfig;
  chunkOptions?: ChunkOptions;
}

export class RAGEngine {
  private vectorStore: VectorStore;
  private retriever: RAGRetriever;
  private generator: ContentGenerator;
  private indexer: DocumentIndexer;
  private apiKey: string;

  constructor(config: RAGEngineConfig, apiKey: string) {
    this.apiKey = apiKey;
    this.vectorStore = new VectorStore(config.vectorStore);
    this.retriever = new RAGRetriever(this.vectorStore);
    this.generator = new ContentGenerator(config.generation, apiKey);
    this.indexer = new DocumentIndexer(config.chunkOptions);
  }

  /**
   * 初始化引擎
   */
  async initialize(): Promise<void> {
    await this.vectorStore.initialize();
  }

  /**
   * 添加文档到知识库
   */
  async addDocument(
    id: string,
    text: string,
    metadata: Record<string, unknown>
  ): Promise<void> {
    const indexed = this.indexer.indexDocument(text, { ...metadata, id });
    await this.vectorStore.addDocuments(
      indexed.chunks.map(chunk => ({
        id: chunk.id,
        content: chunk.content,
        metadata: { ...chunk.metadata, docId: id }
      }))
    );
  }

  /**
   * 问答
   */
  async ask(
    question: string,
    options: RetrievalOptions = {}
  ): Promise<GeneratedContent> {
    const contexts = await this.retriever.retrieve(question, options);
    
    const contextText = contexts
      .map(c => `[${c.sourceTitle}]\n${c.content}`)
      .join('\n\n---\n\n');

    const prompt = PromptBuilder.buildQAPrompt(question, contextText);
    const result = await this.generator.generate(prompt);

    result.citations = contexts.map(c => ({
      sourceId: c.sourceId,
      sourceTitle: c.sourceTitle,
      excerpt: c.highlights[0] || c.content.slice(0, 200),
      relevanceScore: c.score
    }));

    return result;
  }

  /**
   * 流式问答
   */
  async *askStream(
    question: string,
    options: RetrievalOptions = {}
  ): AsyncGenerator<string> {
    const contexts = await this.retriever.retrieve(question, options);
    
    const contextText = contexts
      .map(c => `[${c.sourceTitle}]\n${c.content}`)
      .join('\n\n---\n\n');

    const prompt = PromptBuilder.buildQAPrompt(question, contextText);

    for await (const chunk of this.generator.generateStream(prompt)) {
      yield chunk;
    }
  }

  /**
   * 生成投标内容
   */
  async generateBidContent(
    sectionTitle: string,
    context: string,
    requirements?: string
  ): Promise<GeneratedContent> {
    const prompt = PromptBuilder.buildBidGenerationPrompt(
      sectionTitle,
      context,
      requirements
    );
    return this.generator.generate(prompt);
  }

  /**
   * 删除文档
   */
  async deleteDocument(id: string): Promise<void> {
    // 注意：需要实现根据docId删除所有关联的chunks
    await this.vectorStore.deleteDocument(id);
  }
}

export default RAGEngine;
