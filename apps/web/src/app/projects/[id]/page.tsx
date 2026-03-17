'use client'

import { useEffect, useState, useRef } from 'react'
import Link from 'next/link'
import { useRouter, useParams } from 'next/navigation'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Upload,
  FileText,
  Trash2,
  RefreshCw,
  CheckCircle,
  AlertCircle,
  Loader2,
  Play,
} from 'lucide-react'

interface TenderDocument {
  id: string
  title: string
  file_name: string
  file_path: string
  file_size: number
  document_type: string
  status: string
  page_count?: number
  uploaded_at: string
  extracted_text?: string
}

interface AnalysisResult {
  status: string
  data?: {
    summary?: {
      total_requirements?: number
      mandatory_requirements?: number
      total_scoring_items?: number
      technical_score_weight?: number
      business_score_weight?: number
      total_schedule_items?: number
      total_qualifications?: number
    }
    structure?: Array<{
      title: string
      level: number
      page_number?: number
    }>
    requirements?: Array<{
      id: string
      section: string
      content: string
      level: string
      page_number?: number
    }>
    scoring_criteria?: Array<{
      id: string
      category: string
      item: string
      weight: number
      score_range: string
    }>
    schedule?: Array<{
      id: string
      event: string
      date?: string
      description?: string
    }>
    qualifications?: Array<{
      id: string
      type: string
      name: string
      requirement: string
    }>
    checklist?: Array<{
      id: string
      category: string
      item: string
      requirement: string
    }>
  }
}

export default function ProjectDetailPage() {
  const router = useRouter()
  const params = useParams()
  const projectId = params?.id
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [project, setProject] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [documents, setDocuments] = useState<TenderDocument[]>([])
  const [uploading, setUploading] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null)

  const fetchProject = () => {
    const token = localStorage.getItem('access_token')

    fetch(`http://localhost:8000/api/v1/tenders/${projectId}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) {
          throw new Error('项目不存在')
        }
        return res.json()
      })
      .then((data) => {
        setProject(data)
        setLoading(false)
      })
      .catch((error) => {
        console.error('获取项目失败:', error)
        setLoading(false)
      })
  }

  const fetchDocuments = () => {
    const token = localStorage.getItem('access_token')

    fetch(`http://localhost:8000/api/v1/tender-documents/${projectId}/documents`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) {
          return { items: [], total: 0 }
        }
        return res.json()
      })
      .then((data) => {
        setDocuments(data.items || [])
      })
      .catch(() => {
        setDocuments([])
      })
  }

  const fetchAnalysis = () => {
    const token = localStorage.getItem('access_token')

    fetch(`http://localhost:8000/api/v1/tender-documents/${projectId}/analysis`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) {
          return null
        }
        return res.json()
      })
      .then((data) => {
        setAnalysisResult(data)
      })
      .catch(() => {
        setAnalysisResult(null)
      })
  }

  useEffect(() => {
    const token = localStorage.getItem('access_token')
    if (!token) {
      router.push('/login')
      return
    }

    if (!projectId) return

    fetchProject()
    fetchDocuments()
    fetchAnalysis()
  }, [projectId, router])

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setUploading(true)
    const token = localStorage.getItem('access_token')
    const formData = new FormData()
    formData.append('file', file)

    try {
      await fetch(`http://localhost:8000/api/v1/tender-documents/${projectId}/upload`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      })

      // 刷新文档列表
      setTimeout(() => {
        fetchDocuments()
      }, 1000)
    } catch (error) {
      console.error('Upload failed:', error)
    } finally {
      setUploading(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleAnalyze = async () => {
    setAnalyzing(true)
    const token = localStorage.getItem('access_token')

    try {
      // 使用调试端点进行同步分析
      const response = await fetch(
        `http://localhost:8000/api/v1/tender-documents/${projectId}/analyze-debug`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        }
      )

      const result = await response.json()
      console.log('分析响应:', result)
      alert('分析结果: ' + JSON.stringify(result, null, 2))

      // 刷新分析结果
      fetchAnalysis()
    } catch (error) {
      console.error('Analysis failed:', error)
      alert('分析失败: ' + error)
    } finally {
      setAnalyzing(false)
    }
  }

  const handleDeleteDocument = async (docId: string) => {
    if (!confirm('确定要删除这个招标文件吗？')) return

    const token = localStorage.getItem('access_token')

    try {
      await fetch(`http://localhost:8000/api/v1/tender-documents/${docId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      fetchDocuments()
    } catch (error) {
      console.error('Delete failed:', error)
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />
      case 'processing':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
      case 'failed':
        return <AlertCircle className="w-4 h-4 text-red-500" />
      default:
        return <AlertCircle className="w-4 h-4 text-yellow-500" />
    }
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B'
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div>加载中...</div>
      </div>
    )
  }

  if (!project) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Card>
          <CardContent className="p-6">
            <p>项目不存在</p>
            <Link href="/projects">
              <Button className="mt-4">返回项目列表</Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <Link href="/projects" className="text-xl font-bold">
              BidMaster AI
            </Link>
            <Link href="/dashboard">
              <Button variant="ghost">控制台</Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="container mx-auto px-4 py-8 space-y-6">
        {/* 项目基本信息 */}
        <Card>
          <CardHeader>
            <CardTitle>{project.title}</CardTitle>
            <CardDescription>{project.project_name}</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div>
                <label className="text-sm font-medium text-gray-500">项目编号</label>
                <p>{project.project_number || '-'}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-gray-500">预算</label>
                <p>{project.budget ? `¥${project.budget.toLocaleString()}` : '-'}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-gray-500">状态</label>
                <p>{project.status}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-gray-500">截止时间</label>
                <p>{project.deadline ? new Date(project.deadline).toLocaleDateString() : '-'}</p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* 招标文件管理 */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>招标文件</CardTitle>
              <CardDescription>上传招标文件并自动解析</CardDescription>
            </div>
            <div className="flex gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.doc,.xlsx,.xls"
                onChange={handleFileUpload}
                className="hidden"
              />
              <Button onClick={() => fileInputRef.current?.click()} disabled={uploading}>
                {uploading ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    上传中...
                  </>
                ) : (
                  <>
                    <Upload className="w-4 h-4 mr-2" />
                    上传招标文件
                  </>
                )}
              </Button>
              <Button
                variant="outline"
                onClick={handleAnalyze}
                disabled={analyzing || documents.length === 0}
              >
                {analyzing ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    分析中...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 mr-2" />
                    分析招标文件
                  </>
                )}
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {documents.length === 0 ? (
              <div className="text-center py-8 text-gray-500">
                <FileText className="w-12 h-12 mx-auto mb-4 text-gray-300" />
                <p>暂无招标文件</p>
                <p className="text-sm">点击上方按钮上传招标文件</p>
              </div>
            ) : (
              <div className="space-y-3">
                {/* 文档调试信息 */}
                <div className="text-xs text-gray-400 p-2 bg-gray-50 rounded">
                  文档数量: {documents.length}, 状态: {documents.map((d) => d.status).join(', ')}
                </div>
                {documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between p-4 border rounded-lg bg-white"
                  >
                    <div className="flex items-center gap-3">
                      <FileText className="w-8 h-8 text-blue-500" />
                      <div>
                        <p className="font-medium">{doc.title}</p>
                        <p className="text-sm text-gray-500">
                          {formatFileSize(doc.file_size)} · {getStatusIcon(doc.status)}
                          <span className="ml-2">{doc.status}</span>
                        </p>
                        {/* 调试：显示是否有提取的文本 */}
                        {doc.extracted_text && (
                          <p className="text-xs text-green-500">
                            已提取文本: {doc.extracted_text.length} 字符
                          </p>
                        )}
                      </div>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => handleDeleteDocument(doc.id)}
                    >
                      <Trash2 className="w-4 h-4 text-red-500" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* 分析结果调试信息 */}
        {analysisResult && (
          <div className="text-sm text-gray-500 p-2 bg-gray-100 rounded">
            调试: status={analysisResult.status}, hasData={!!analysisResult.data}, dataKeys=
            {analysisResult.data ? Object.keys(analysisResult.data).join(',') : 'none'}
          </div>
        )}

        {/* 分析结果 */}
        {analysisResult && analysisResult.status === 'completed' && analysisResult.data && (
          <Card>
            <CardHeader>
              <CardTitle>招标文件分析结果</CardTitle>
              <CardDescription>基于AI自动解析的招标文件关键信息</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* 摘要统计 */}
              {analysisResult.data.summary && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-4 bg-blue-50 rounded-lg">
                    <p className="text-2xl font-bold text-blue-600">
                      {analysisResult.data.summary.total_requirements || 0}
                    </p>
                    <p className="text-sm text-gray-600">总需求条款</p>
                  </div>
                  <div className="p-4 bg-red-50 rounded-lg">
                    <p className="text-2xl font-bold text-red-600">
                      {analysisResult.data.summary.mandatory_requirements || 0}
                    </p>
                    <p className="text-sm text-gray-600">必须响应条款</p>
                  </div>
                  <div className="p-4 bg-green-50 rounded-lg">
                    <p className="text-2xl font-bold text-green-600">
                      {analysisResult.data.summary.total_scoring_items || 0}
                    </p>
                    <p className="text-sm text-gray-600">评分项</p>
                  </div>
                  <div className="p-4 bg-purple-50 rounded-lg">
                    <p className="text-2xl font-bold text-purple-600">
                      {analysisResult.data.checklist?.length || 0}
                    </p>
                    <p className="text-sm text-gray-600">检查清单项</p>
                  </div>
                </div>
              )}

              {/* 评分标准 */}
              {analysisResult.data.scoring_criteria &&
                analysisResult.data.scoring_criteria.length > 0 && (
                  <div>
                    <h3 className="font-medium mb-3 flex items-center">
                      <span className="bg-green-100 text-green-800 text-xs px-2 py-1 rounded mr-2">
                        评分标准
                      </span>
                    </h3>
                    <div className="grid gap-2">
                      {analysisResult.data.scoring_criteria
                        .slice(0, 10)
                        .map((item: any, idx: number) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between p-3 border rounded-lg bg-white"
                          >
                            <div>
                              <span className="text-sm font-medium">{item.item}</span>
                              <span className="text-xs text-gray-500 ml-2">({item.category})</span>
                            </div>
                            <span className="text-sm font-bold text-green-600">
                              {item.weight}分
                            </span>
                          </div>
                        ))}
                    </div>
                  </div>
                )}

              {/* 时间节点 */}
              {analysisResult.data.schedule && analysisResult.data.schedule.length > 0 && (
                <div>
                  <h3 className="font-medium mb-3 flex items-center">
                    <span className="bg-orange-100 text-orange-800 text-xs px-2 py-1 rounded mr-2">
                      时间节点
                    </span>
                  </h3>
                  <div className="space-y-2">
                    {analysisResult.data.schedule.slice(0, 8).map((item: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex items-center gap-3 p-3 border rounded-lg bg-white"
                      >
                        <div className="w-24 text-sm font-medium text-orange-600">{item.event}</div>
                        <div className="text-sm">{item.date || item.description?.slice(0, 50)}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* 资质要求 */}
              {analysisResult.data.qualifications &&
                analysisResult.data.qualifications.length > 0 && (
                  <div>
                    <h3 className="font-medium mb-3 flex items-center">
                      <span className="bg-purple-100 text-purple-800 text-xs px-2 py-1 rounded mr-2">
                        资质要求
                      </span>
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {analysisResult.data.qualifications
                        .slice(0, 10)
                        .map((item: any, idx: number) => (
                          <span
                            key={idx}
                            className="px-3 py-1 bg-purple-50 text-purple-700 rounded-full text-sm"
                          >
                            {item.name}
                          </span>
                        ))}
                    </div>
                  </div>
                )}

              {/* 必须响应条款 */}
              {analysisResult.data.requirements &&
                analysisResult.data.requirements.filter((r: any) => r.level === 'mandatory')
                  .length > 0 && (
                  <div>
                    <h3 className="font-medium mb-3 flex items-center">
                      <span className="bg-red-100 text-red-800 text-xs px-2 py-1 rounded mr-2">
                        必须响应条款
                      </span>
                    </h3>
                    <div className="space-y-2">
                      {analysisResult.data.requirements
                        .filter((r: any) => r.level === 'mandatory')
                        .slice(0, 5)
                        .map((item: any, idx: number) => (
                          <div
                            key={idx}
                            className="p-3 border border-l-4 border-l-red-500 rounded-lg bg-white"
                          >
                            <p className="text-sm">{item.content?.slice(0, 100)}</p>
                            <p className="text-xs text-gray-500 mt-1">{item.section}</p>
                          </div>
                        ))}
                    </div>
                  </div>
                )}

              {/* 检查清单 */}
              {analysisResult.data.checklist && analysisResult.data.checklist.length > 0 && (
                <div>
                  <h3 className="font-medium mb-3 flex items-center">
                    <span className="bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded mr-2">
                      投标检查清单
                    </span>
                    <span className="text-xs text-gray-500">
                      共{analysisResult.data.checklist.length}项
                    </span>
                  </h3>
                  <div className="grid md:grid-cols-2 gap-2 max-h-64 overflow-y-auto">
                    {analysisResult.data.checklist.map((item: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex items-center gap-2 p-2 border rounded bg-white"
                      >
                        <input type="checkbox" className="w-4 h-4 rounded" />
                        <span className="text-sm truncate">{item.item}</span>
                        <span className="text-xs text-gray-400 shrink-0">({item.category})</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {/* 操作按钮 */}
        <div className="flex gap-4">
          <Link href={`/projects/${projectId}/chat`}>
            <Button>AI 对话</Button>
          </Link>
          <Link href="/projects">
            <Button variant="outline">返回列表</Button>
          </Link>
        </div>
      </main>
    </div>
  )
}
