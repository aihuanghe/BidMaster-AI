'use client'

import { useState } from 'react'
import { ExternalLink, FileText, Image, Table } from 'lucide-react'

interface CitationData {
  source: string
  content: string
  page?: number
  type?: 'text' | 'table' | 'image'
  url?: string
}

interface CitationTooltipProps {
  citation: CitationData
  index: number
}

export function CitationTooltip({ citation, index }: CitationTooltipProps) {
  const [isOpen, setIsOpen] = useState(false)

  const getIcon = () => {
    switch (citation.type) {
      case 'table':
        return <Table className="w-3 h-3" />
      case 'image':
        return <Image className="w-3 h-3" />
      default:
        return <FileText className="w-3 h-3" />
    }
  }

  return (
    <div
      className="relative inline-block"
      onMouseEnter={() => setIsOpen(true)}
      onMouseLeave={() => setIsOpen(false)}
    >
      {/* 引用标记 */}
      <sup className="cursor-pointer text-blue-600 hover:text-blue-800 font-medium">
        [^ {index} ^]
      </sup>

      {/* 悬浮提示 */}
      {isOpen && (
        <div className="absolute z-50 bottom-full left-0 mb-2 w-80 bg-white rounded-lg shadow-lg border border-gray-200 p-3">
          {/* 来源标题 */}
          <div className="flex items-center gap-2 mb-2">
            {getIcon()}
            <span className="font-medium text-sm text-gray-900 truncate">{citation.source}</span>
            {citation.page && <span className="text-xs text-gray-500">第{citation.page}页</span>}
          </div>

          {/* 内容预览 */}
          <div className="text-xs text-gray-600 line-clamp-3 mb-2">{citation.content}</div>

          {/* 底部操作 */}
          <div className="flex justify-between items-center pt-2 border-t">
            <button className="text-xs text-blue-600 hover:text-blue-800 flex items-center gap-1">
              <FileText className="w-3 h-3" />
              查看原文
            </button>
            {citation.url && (
              <a
                href={citation.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-gray-500 hover:text-gray-700 flex items-center gap-1"
              >
                <ExternalLink className="w-3 h-3" />
                打开
              </a>
            )}
          </div>

          {/* 箭头 */}
          <div className="absolute top-full left-4 w-0 h-0 border-l-4 border-r-4 border-t-4 border-l-transparent border-r-transparent border-t-gray-200" />
        </div>
      )}
    </div>
  )
}

/* 引用列表组件 - 用于展示所有引用 */
interface CitationListProps {
  citations: Array<{
    source: string
    content: string
    page?: number
    type?: 'text' | 'table' | 'image'
  }>
}

export function CitationList({ citations }: CitationListProps) {
  if (!citations || citations.length === 0) {
    return null
  }

  return (
    <div className="mt-4 pt-4 border-t">
      <h4 className="text-sm font-medium text-gray-700 mb-3">引用来源</h4>
      <div className="space-y-2">
        {citations.map((citation, idx) => (
          <div key={idx} className="flex gap-3 p-2 bg-gray-50 rounded text-sm">
            <span className="text-blue-600 font-medium shrink-0">[^ {idx + 1} ^]</span>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-medium text-gray-900 truncate">{citation.source}</span>
                {citation.page && (
                  <span className="text-xs text-gray-500 shrink-0">第{citation.page}页</span>
                )}
              </div>
              <p className="text-xs text-gray-500 line-clamp-2 mt-1">{citation.content}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

/* 可点击的引用组件 - 点击跳转 */
interface ClickableCitationProps {
  citation: CitationData
  index: number
  onClick?: () => void
}

export function ClickableCitation({ citation, index, onClick }: ClickableCitationProps) {
  return (
    <button
      onClick={onClick}
      className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 underline"
    >
      <sup>[^{index}^]</sup>
      <ExternalLink className="w-3 h-3" />
    </button>
  )
}
