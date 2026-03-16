/**
 * RAG 生成器 - 内容生成模块
 * 负责基于检索结果生成回答内容
 */

export interface GenerationConfig {
  model: string;
  temperature?: number;
  maxTokens?: number;
  topP?: number;
  baseUrl?: string;
}

export interface GenerationPrompt {
  systemPrompt: string;
  userPrompt: string;
}

export interface GeneratedContent {
  content: string;
  citations: Array<{
    sourceId: string;
    sourceTitle: string;
    excerpt: string;
    relevanceScore: number;
  }>;
  tokensUsed?: number;
}

/**
 * 提示词模板构建器
 */
export class PromptBuilder {
  /**
   * 构建投标文件生成提示词
   */
  static buildBidGenerationPrompt(
    sectionTitle: string,
    context: string,
    requirements?: string
  ): GenerationPrompt {
    const systemPrompt = `你是一位专业的投标文件编写专家，擅长编写各类招标项目的投标文件。
你的任务是根据招标文件要求和相关资料，生成高质量、专业规范的投标内容。
请确保：
1. 内容准确、完整、条理清晰
2. 使用专业的商务语言
3. 严格按照招标文件的要求格式编写
4. 突出投标公司的优势和能力`;

    const userPrompt = `请为以下投标章节生成内容：

章节标题：${sectionTitle}

相关参考资料：
${context}

${requirements ? `特别要求：\n${requirements}` : ''}

请生成符合投标规范的内容，要求专业、完整、可直接使用。`;

    return { systemPrompt, userPrompt };
  }

  /**
   * 构建问答提示词
   */
  static buildQAPrompt(
    question: string,
    context: string
  ): GenerationPrompt {
    const systemPrompt = `你是一位专业的投标顾问，擅长回答关于招标文件、投标流程等相关问题。
请基于提供的参考资料，用专业、易懂的语言回答用户的问题。
如果参考资料中没有足够信息，请明确说明，并给出合理的建议。`;

    const userPrompt = `用户问题：${question}

参考资料：
${context}

请回答用户的问题，并注明参考来源。`;

    return { systemPrompt, userPrompt };
  }

  /**
   * 构建知识库问答提示词
   */
  static buildKnowledgeQAPrompt(
    question: string,
    context: string
  ): GenerationPrompt {
    const systemPrompt = `你是一位专业的知识库问答助手。
请基于提供的知识库内容，回答用户的问题。
请用简洁、准确的语言回答，并适当引用相关内容。`;

    const userPrompt = `问题：${question}

知识库内容：
${context}

请基于以上内容回答问题。`;

    return { systemPrompt, userPrompt };
  }

  /**
   * 构建摘要生成提示词
   */
  static buildSummaryPrompt(
    content: string,
    maxLength?: number
  ): GenerationPrompt {
    const systemPrompt = `你是一位专业的文本摘要专家。
请为提供的文本生成简洁、准确的摘要，保留关键信息。`;

    const userPrompt = `请为以下内容生成摘要${maxLength ? `（不超过${maxLength}字）` : ''}：

${content}

摘要：` ;

    return { systemPrompt, userPrompt };
  }

  /**
   * 构建内容润色提示词
   */
  static buildPolishingPrompt(
    content: string,
    style?: 'formal' | 'professional' | 'concise'
  ): GenerationPrompt {
    const styleGuide = {
      formal: '使用正式、商务的语言风格',
      professional: '使用专业术语，保持专业性',
      concise: '简洁明了，突出重点'
    };

    const systemPrompt = `你是一位专业的文字润色专家。
请根据指定风格优化文本内容。`;

    const userPrompt = `请润色以下内容（${styleGuide[style || 'professional']}）：

原文：
${content}

润色后：` ;

    return { systemPrompt, userPrompt };
  }
}

/**
 * AI内容生成器
 * 注意：这是一个接口实现，实际使用时需要根据不同的AI提供商进行具体实现
 */
export class ContentGenerator {
  private config: GenerationConfig;
  private apiKey: string;

  constructor(config: GenerationConfig, apiKey: string) {
    this.config = config;
    this.apiKey = apiKey;
  }

  /**
   * 生成内容
   */
  async generate(prompt: GenerationPrompt): Promise<GeneratedContent> {
    const response = await fetch(this.config.baseUrl || 'https://api.openai.com/v1/chat/completions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${this.apiKey}`
      },
      body: JSON.stringify({
        model: this.config.model,
        messages: [
          { role: 'system', content: prompt.systemPrompt },
          { role: 'user', content: prompt.userPrompt }
        ],
        temperature: this.config.temperature || 0.7,
        max_tokens: this.config.maxTokens || 4000,
        top_p: this.config.topP || 1
      })
    });

    if (!response.ok) {
      throw new Error(`Generation API error: ${response.statusText}`);
    }

    const data = await response.json();
    
    return {
      content: data.choices?.[0]?.message?.content || '',
      tokensUsed: data.usage?.total_tokens
    };
  }

  /**
   * 流式生成内容
   */
  async *generateStream(prompt: GenerationPrompt): AsyncGenerator<string> {
    const response = await fetch(this.config.baseUrl || 'https://api.openai.com/v1/chat/completions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${this.apiKey}`
      },
      body: JSON.stringify({
        model: this.config.model,
        messages: [
          { role: 'system', content: prompt.systemPrompt },
          { role: 'user', content: prompt.userPrompt }
        ],
        temperature: this.config.temperature || 0.7,
        max_tokens: this.config.maxTokens || 4000,
        top_p: this.config.topP || 1,
        stream: true
      })
    });

    if (!response.ok) {
      throw new Error(`Generation API error: ${response.statusText}`);
    }

    if (!response.body) {
      throw new Error('No response body');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split('\n').filter(line => line.trim() !== '');

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') return;

          try {
            const parsed = JSON.parse(data);
            const content = parsed.choices?.[0]?.delta?.content;
            if (content) {
              yield content;
            }
          } catch {
            continue;
          }
        }
      }
    }
  }
}
