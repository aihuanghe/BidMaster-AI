'use client'

import { useState, useRef, useEffect } from 'react'
import { Send, FileText, Download, RefreshCw, Copy, Check, MessageSquare, X } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { CitationTooltip } from '@/components/citation/CitationTooltip'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: Array<{
    source: string
    content: string
    page?: number
  }>
  loading?: boolean
}

interface TenderSection {
  id: string
  title: string
  level: number
  pageNumber?: number
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sections, setSections] = useState<TenderSection[]>([])
  const [showSidebar, setShowSidebar] = useState(true)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const handleSend = async () => {
    if (!input.trim() || loading) return

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input,
    }

    setMessages((prev) => [...prev, userMessage])
    setInput('')
    setLoading(true)

    const assistantMessage: Message = {
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: '',
      loading: true,
    }

    setMessages((prev) => [...prev, assistantMessage])

    try {
      const token = localStorage.getItem('access_token')
      const response = await fetch('http://localhost:8000/api/v1/chat/message', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message: input,
          conversation_id: 'default',
        }),
      })

      const data = await response.json()

      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantMessage.id
            ? {
                ...msg,
                content: data.content || data.message?.content || '',
                citations: data.citations || [],
                loading: false,
              }
            : msg
        )
      )
    } catch (error) {
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantMessage.id
            ? { ...msg, content: '抱歉，发生了错误，请稍后重试。', loading: false }
            : msg
        )
      )
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
  }

  const handleQuickCommand = (command: string) => {
    setInput(command)
    inputRef.current?.focus()
  }

  const handleSectionClick = (section: TenderSection) => {
    setInput(`生成 ${section.title} 章节`)
  }

  return (
    <div className="flex h-[calc(100vh-4rem)]">
      {/* 侧边栏 - 招标文件结构 */}
      {showSidebar && (
        <div className="w-64 border-r bg-gray-50 flex flex-col">
          <div className="p-4 border-b flex items-center justify-between">
            <h2 className="font-semibold">招标文件结构</h2>
            <button onClick={() => setShowSidebar(false)} className="text-gray-500">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2">
            {sections.length > 0 ? (
              sections.map((section, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSectionClick(section)}
                  className={`w-full text-left px-3 py-2 text-sm rounded hover:bg-gray-200 ${
                    section.level === 1 ? 'font-semibold' : ''
                  }`}
                  style={{ paddingLeft: `${(section.level - 1) * 12 + 12}px` }}
                >
                  {section.title}
                </button>
              ))
            ) : (
              <div className="text-sm text-gray-500 p-3">暂无招标文件结构</div>
            )}
          </div>
        </div>
      )}

      {/* 主聊天区域 */}
      <div className="flex-1 flex flex-col">
        {/* 聊天标题 */}
        <div className="border-b p-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            {!showSidebar && (
              <button onClick={() => setShowSidebar(true)} className="text-gray-500">
                <FileText className="w-5 h-5" />
              </button>
            )}
            <h1 className="font-semibold">智能投标助手</h1>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => handleQuickCommand('/生成方案')}
              className="text-sm px-3 py-1 bg-blue-50 text-blue-600 rounded hover:bg-blue-100"
            >
              /生成方案
            </button>
            <button
              onClick={() => handleQuickCommand('/检查清单')}
              className="text-sm px-3 py-1 bg-green-50 text-green-600 rounded hover:bg-green-100"
            >
              /检查清单
            </button>
            <button
              onClick={() => handleQuickCommand('/导出')}
              className="text-sm px-3 py-1 bg-purple-50 text-purple-600 rounded hover:bg-purple-100"
            >
              /导出
            </button>
          </div>
        </div>

        {/* 消息列表 */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && (
            <div className="text-center text-gray-500 mt-20">
              <MessageSquare className="w-16 h-16 mx-auto mb-4 text-gray-300" />
              <p className="text-lg mb-2">欢迎使用智能投标助手</p>
              <p className="text-sm">我可以帮您：</p>
              <ul className="text-sm mt-2 space-y-1">
                <li>• 生成投标文件章节内容</li>
                <li>• 编写技术方案和商务方案</li>
                <li>• 生成点对点应答表</li>
                <li>• 解答招标文件相关问题</li>
              </ul>
            </div>
          )}

          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[80%] rounded-lg p-4 ${
                  message.role === 'user' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-900'
                }`}
              >
                {message.loading ? (
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                    <div
                      className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
                      style={{ animationDelay: '0.1s' }}
                    />
                    <div
                      className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
                      style={{ animationDelay: '0.2s' }}
                    />
                  </div>
                ) : (
                  <>
                    <div className="prose prose-sm max-w-none">
                      <ReactMarkdown
                        components={{
                          a: ({ href, children }) => (
                            <a
                              href={href}
                              className="text-blue-600 underline"
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              {children}
                            </a>
                          ),
                          table: ({ children }) => (
                            <div className="overflow-x-auto">
                              <table className="min-w-full border-collapse border border-gray-300">
                                {children}
                              </table>
                            </div>
                          ),
                          th: ({ children }) => (
                            <th className="border border-gray-300 px-3 py-2 bg-gray-50 text-left">
                              {children}
                            </th>
                          ),
                          td: ({ children }) => (
                            <td className="border border-gray-300 px-3 py-2">{children}</td>
                          ),
                        }}
                      >
                        {message.content}
                      </ReactMarkdown>
                    </div>

                    {/* 引用标注 */}
                    {message.citations && message.citations.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-gray-200">
                        <div className="flex flex-wrap gap-2">
                          {message.citations.map((citation, idx) => (
                            <CitationTooltip key={idx} citation={citation} index={idx + 1} />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* 操作按钮 */}
                    {message.role === 'assistant' && message.content && (
                      <div className="mt-2 flex gap-2">
                        <button
                          onClick={() => copyToClipboard(message.content)}
                          className="text-xs flex items-center gap-1 text-gray-500 hover:text-gray-700"
                        >
                          <Copy className="w-3 h-3" />
                          复制
                        </button>
                        <button className="text-xs flex items-center gap-1 text-gray-500 hover:text-gray-700">
                          <RefreshCw className="w-3 h-3" />
                          重新生成
                        </button>
                        <button className="text-xs flex items-center gap-1 text-gray-500 hover:text-gray-700">
                          <Download className="w-3 h-3" />
                          导出
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* 输入区域 */}
        <div className="border-t p-4">
          <div className="flex gap-2">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入消息... (Shift+Enter 换行)"
              className="flex-1 border rounded-lg px-4 py-2 resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
              rows={2}
            />
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            提示：使用 @知识库 引用知识库内容，使用 /命令 快速操作
          </p>
        </div>
      </div>
    </div>
  )
}
