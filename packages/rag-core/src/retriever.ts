/**
 * RAG 检索器 - 智能检索模块
 * 负责从向量库中检索相关文档并进行后处理
 */

import { VectorStore, SearchResult } from './vector_store';

export interface RetrievalOptions {
  topK?: number;
  minScore?: number;
  filter?: Record<string, unknown>;
  rerank?: boolean;
}

export interface RetrievedContext {
  content: string;
  sourceId: string;
  sourceTitle: string;
  sourceType: string;
  score: number;
  highlights: string[];
}

/**
 * RAG检索器
 * 负责从向量库中检索相关文档
 */
export class RAGRetriever {
  private vectorStore: VectorStore;

  constructor(vectorStore: VectorStore) {
    this.vectorStore = vectorStore;
  }

  /**
   * 检索相关文档
   */
  async retrieve(
    query: string,
    options: RetrievalOptions = {}
  ): Promise<RetrievedContext[]> {
    const {
      topK = 5,
      minScore = 0.5,
      filter,
      rerank = false
    } = options;

    const results = await this.vectorStore.similaritySearch(
      query,
      topK * 2,
      filter
    );

    let filteredResults = results.filter(r => r.score >= minScore);

    if (rerank) {
      filteredResults = await this.rerankResults(query, filteredResults);
    }

    return filteredResults.slice(0, topK).map(result => ({
      content: result.content,
      sourceId: result.id,
      sourceTitle: result.metadata.title as string || 'Unknown',
      sourceType: result.metadata.type as string || 'document',
      score: result.score,
      highlights: this.extractHighlights(result.content, query)
    }));
  }

  /**
   * 多查询检索
   */
  async multiQueryRetrieve(
    queries: string[],
    options: RetrievalOptions = {}
  ): Promise<RetrievedContext[]> {
    const allResults: RetrievedContext[] = [];

    for (const query of queries) {
      const results = await this.retrieve(query, options);
      allResults.push(...results);
    }

    // 去重并按分数排序
    const uniqueResults = this.deduplicateResults(allResults);
    return uniqueResults.slice(0, options.topK || 5);
  }

  /**
   * 结果重排序
   */
  private async rerankResults(
    query: string,
    results: SearchResult[]
  ): Promise<SearchResult[]> {
    // 简单的重排序：基于关键词匹配度
    const queryTerms = query.toLowerCase().split(/\s+/);
    
    return results.map(result => {
      const content = result.content.toLowerCase();
      let matchScore = 0;
      
      for (const term of queryTerms) {
        if (content.includes(term)) {
          matchScore += 1;
        }
      }
      
      return {
        ...result,
        score: result.score * (1 + matchScore * 0.1)
      };
    }).sort((a, b) => b.score - a.score);
  }

  /**
   * 提取高亮片段
   */
  private extractHighlights(content: string, query: string): string[] {
    const highlights: string[] = [];
    const queryTerms = query.toLowerCase().split(/\s+/);
    const sentences = content.split(/[。！？\n]/);

    for (const sentence of sentences) {
      const lowerSentence = sentence.toLowerCase();
      for (const term of queryTerms) {
        if (lowerSentence.includes(term) && sentence.trim()) {
          highlights.push(sentence.trim());
          break;
        }
      }
    }

    return highlights.slice(0, 3);
  }

  /**
   * 去重
   */
  private deduplicateResults(results: RetrievedContext[]): RetrievedContext[] {
    const seen = new Set<string>();
    const unique: RetrievedContext[] = [];

    for (const result of results) {
      if (!seen.has(result.sourceId)) {
        seen.add(result.sourceId);
        unique.push(result);
      }
    }

    return unique.sort((a, b) => b.score - a.score);
  }
}
