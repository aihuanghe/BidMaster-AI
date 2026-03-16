/**
 * RAG 核心引擎 - 向量检索模块
 * 负责文档向量化、存储和相似度检索
 */

import { ChromaClient, Collection, Embeddings } from 'chromadb';

export interface VectorStoreConfig {
  persistDirectory?: string;
  collectionName: string;
}

export interface SearchResult {
  id: string;
  content: string;
  metadata: Record<string, unknown>;
  score: number;
}

export interface EmbeddingOptions {
  chunkSize?: number;
  chunkOverlap?: number;
}

/**
 * RAG向量存储引擎
 * 使用ChromaDB作为向量数据库，支持文档嵌入和相似度检索
 */
export class VectorStore {
  private client: ChromaClient;
  private collection: Collection | null = null;
  private collectionName: string;
  private embedder: Embeddings | null = null;

  constructor(config: VectorStoreConfig) {
    this.collectionName = config.collectionName;
    this.client = new ChromaClient({
      path: config.persistDirectory || 'http://localhost:8000'
    });
  }

  /**
   * 初始化集合
   */
  async initialize(): Promise<void> {
    try {
      this.collection = await this.client.getOrCreateCollection({
        name: this.collectionName
      });
    } catch (error) {
      console.error('Failed to initialize collection:', error);
      throw error;
    }
  }

  /**
   * 设置嵌入模型
   */
  setEmbedder(embedder: Embeddings): void {
    this.embedder = embedder;
  }

  /**
   * 添加文档到向量库
   */
  async addDocuments(
    documents: Array<{ id: string; content: string; metadata?: Record<string, unknown> }>
  ): Promise<void> {
    if (!this.collection) {
      throw new Error('Collection not initialized');
    }

    if (!this.embedder) {
      throw new Error('Embedder not set');
    }

    const embeddings = await this.embedder.embedDocuments(documents.map(d => d.content));
    const ids = documents.map(d => d.id);
    const metadatas = documents.map(d => d.metadata || {});
    const documents_content = documents.map(d => d.content);

    await this.collection.add({
      ids,
      embeddings,
      metadatas,
      documents: documents_content
    });
  }

  /**
   * 相似度检索
   */
  async similaritySearch(
    query: string,
    topK: number = 5,
    filter?: Record<string, unknown>
  ): Promise<SearchResult[]> {
    if (!this.collection) {
      throw new Error('Collection not initialized');
    }

    if (!this.embedder) {
      throw new Error('Embedder not set');
    }

    const queryEmbedding = await this.embedder.embedDocuments([query]);

    const results = await this.collection.query({
      queryEmbeddings: queryEmbedding,
      nResults: topK,
      where: filter
    });

    const searchResults: SearchResult[] = [];
    
    if (results.ids && results.ids[0]) {
      for (let i = 0; i < results.ids[0].length; i++) {
        searchResults.push({
          id: results.ids[0][i],
          content: results.documents?.[0]?.[i] || '',
          metadata: results.metadatas?.[0]?.[i] || {},
          score: 1 - (results.distances?.[0]?.[i] || 1)
        });
      }
    }

    return searchResults;
  }

  /**
   * 删除文档
   */
  async deleteDocument(id: string): Promise<void> {
    if (!this.collection) {
      throw new Error('Collection not initialized');
    }

    await this.collection.delete({
      ids: [id]
    });
  }

  /**
   * 删除集合
   */
  async deleteCollection(): Promise<void> {
    await this.client.deleteCollection({
      name: this.collectionName
    });
    this.collection = null;
  }

  /**
   * 获取集合信息
   */
  async getCollectionInfo(): Promise<{ name: string; count: number }> {
    if (!this.collection) {
      throw new Error('Collection not initialized');
    }

    const count = await this.collection.count();
    return {
      name: this.collectionName,
      count
    };
  }
}

/**
 * 创建默认嵌入函数
 */
export function createDefaultEmbedder(apiKey: string, baseUrl?: string): Embeddings {
  return {
    embedDocuments: async (documents: string[]): Promise<number[][]> => {
      const response = await fetch(baseUrl || 'https://api.openai.com/v1/embeddings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${apiKey}`
        },
        body: JSON.stringify({
          model: 'text-embedding-ada-002',
          input: documents
        })
      });

      if (!response.ok) {
        throw new Error(`Embedding API error: ${response.statusText}`);
      }

      const data = await response.json();
      return data.data.map((item: { embedding: number[] }) => item.embedding);
    },
    embedQuery: async (query: string): Promise<number[]> => {
      const response = await fetch(baseUrl || 'https://api.openai.com/v1/embeddings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${apiKey}`
        },
        body: JSON.stringify({
          model: 'text-embedding-ada-002',
          input: query
        })
      });

      if (!response.ok) {
        throw new Error(`Embedding API error: ${response.statusText}`);
      }

      const data = await response.json();
      return data.data[0].embedding;
    }
  };
}
