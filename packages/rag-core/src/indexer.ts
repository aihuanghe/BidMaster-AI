/**
 * RAG 索引器 - 文档处理模块
 * 负责文档分块、向量化、索引创建
 */

export interface ChunkOptions {
  chunkSize?: number;
  chunkOverlap?: number;
}

export interface IndexedDocument {
  id: string;
  chunks: Array<{
    id: string;
    content: string;
    metadata: Record<string, unknown>;
  }>;
}

/**
 * 文本分块器
 * 将长文本分割成较小的块以便向量化
 */
export class TextChunker {
  private chunkSize: number;
  private chunkOverlap: number;

  constructor(options: ChunkOptions = {}) {
    this.chunkSize = options.chunkSize || 1000;
    this.chunkOverlap = options.chunkOverlap || 200;
  }

  /**
   * 分块文本
   */
  chunkText(text: string, metadata: Record<string, unknown> = {}): IndexedDocument {
    const docId = metadata.id as string || `doc_${Date.now()}`;
    const chunks: Array<{ id: string; content: string; metadata: Record<string, unknown> }> = [];
    
    // 按段落分割
    const paragraphs = text.split(/\n\n+/);
    let currentChunk = '';
    let chunkIndex = 0;

    for (const paragraph of paragraphs) {
      if (currentChunk.length + paragraph.length > this.chunkSize && currentChunk.length > 0) {
        chunks.push({
          id: `${docId}_chunk_${chunkIndex}`,
          content: currentChunk.trim(),
          metadata: { ...metadata, chunkIndex }
        });
        chunkIndex++;
        
        // 保留重叠部分
        const overlapText = currentChunk.slice(-this.chunkOverlap);
        currentChunk = overlapText + '\n\n' + paragraph;
      } else {
        currentChunk += '\n\n' + paragraph;
      }
    }

    // 处理最后一个块
    if (currentChunk.trim()) {
      chunks.push({
        id: `${docId}_chunk_${chunkIndex}`,
        content: currentChunk.trim(),
        metadata: { ...metadata, chunkIndex }
      });
    }

    return { id: docId, chunks };
  }

  /**
   * 按句子分块
   */
  chunkBySentences(text: string, metadata: Record<string, unknown> = {}): IndexedDocument {
    const docId = metadata.id as string || `doc_${Date.now()}`;
    const chunks: Array<{ id: string; content: string; metadata: Record<string, unknown> }> = [];
    
    // 按句子分割
    const sentences = text.split(/(?<=[。！？])\s*/);
    let currentChunk = '';
    let chunkIndex = 0;

    for (const sentence of sentences) {
      if (currentChunk.length + sentence.length > this.chunkSize && currentChunk.length > 0) {
        chunks.push({
          id: `${docId}_chunk_${chunkIndex}`,
          content: currentChunk.trim(),
          metadata: { ...metadata, chunkIndex }
        });
        chunkIndex++;
        currentChunk = sentence;
      } else {
        currentChunk += sentence;
      }
    }

    if (currentChunk.trim()) {
      chunks.push({
        id: `${docId}_chunk_${chunkIndex}`,
        content: currentChunk.trim(),
        metadata: { ...metadata, chunkIndex }
      });
    }

    return { id: docId, chunks };
  }

  /**
   * 递归分块（适合结构化文档）
   */
  chunkRecursive(text: string, metadata: Record<string, unknown> = {}): IndexedDocument {
    const docId = metadata.id as string || `doc_${Date.now()}`;
    const chunks: Array<{ id: string; content: string; metadata: Record<string, unknown> }> = [];
    
    // 先按标题分割
    const sections = text.split(/(?=^#{1,6}\s)/m);
    let chunkIndex = 0;

    for (const section of sections) {
      if (!section.trim()) continue;

      if (section.length <= this.chunkSize) {
        chunks.push({
          id: `${docId}_chunk_${chunkIndex}`,
          content: section.trim(),
          metadata: { ...metadata, chunkIndex }
        });
        chunkIndex++;
      } else {
        // 章节过长，进一步分割
        const subChunks = this.chunkText(section, metadata);
        for (const subChunk of subChunks.chunks) {
          chunks.push({
            id: `${docId}_chunk_${chunkIndex}`,
            content: subChunk.content,
            metadata: { ...subChunk.metadata, chunkIndex }
          });
          chunkIndex++;
        }
      }
    }

    return { id: docId, chunks };
  }
}

/**
 * 文档索引器
 * 负责将文档分块并准备向量化
 */
export class DocumentIndexer {
  private chunker: TextChunker;

  constructor(options: ChunkOptions = {}) {
    this.chunker = new TextChunker(options);
  }

  /**
   * 索引单个文档
   */
  indexDocument(
    text: string,
    metadata: Record<string, unknown>
  ): IndexedDocument {
    return this.chunker.chunkText(text, metadata);
  }

  /**
   * 批量索引文档
   */
  indexBatch(
    documents: Array<{ text: string; metadata: Record<string, unknown> }>
  ): IndexedDocument[] {
    return documents.map(doc => this.indexDocument(doc.text, doc.metadata));
  }

  /**
   * 从HTML提取文本并索引
   */
  indexHTML(html: string, metadata: Record<string, unknown>): IndexedDocument {
    // 简单HTML标签去除
    const text = html
      .replace(/<script[^>]*>[\s\S]*?<\/script>/gi, '')
      .replace(/<style[^>]*>[\s\S]*?<\/style>/gi, '')
      .replace(/<[^>]+>/g, '\n')
      .replace(/&nbsp;/g, ' ')
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&amp;/g, '&')
      .trim();

    return this.indexDocument(text, metadata);
  }

  /**
   * 从Markdown提取文本并索引
   */
  indexMarkdown(markdown: string, metadata: Record<string, unknown>): IndexedDocument {
    // 保留标题结构
    return this.chunker.chunkRecursive(markdown, metadata);
  }
}
