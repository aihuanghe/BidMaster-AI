import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FileText, MessageSquare, Database, Layout, ArrowRight, Sparkles } from 'lucide-react';

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-blue-50 to-white">
      {/* 导航栏 */}
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="container mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Sparkles className="h-8 w-8 text-primary" />
            <span className="text-xl font-bold">BidMaster AI</span>
          </div>
          <nav className="hidden md:flex items-center space-x-6">
            <Link href="/projects" className="text-sm font-medium hover:text-primary">
              项目管理
            </Link>
            <Link href="/knowledge" className="text-sm font-medium hover:text-primary">
              知识库
            </Link>
            <Link href="/templates" className="text-sm font-medium hover:text-primary">
              模板库
            </Link>
            <Link href="/login">
              <Button variant="outline">登录</Button>
            </Link>
            <Link href="/register">
              <Button>开始使用</Button>
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero区域 */}
      <section className="py-20 md:py-32">
        <div className="container mx-auto px-4 text-center">
          <h1 className="text-4xl md:text-6xl font-bold tracking-tight mb-6">
            智能投标文件辅助编写工具
          </h1>
          <p className="text-xl text-muted-foreground max-w-2xl mx-auto mb-8">
            基于AI技术，自动解析招标文件，智能生成投标内容，
            大幅提升投标文件编写效率和质量
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link href="/register">
              <Button size="lg" className="text-lg px-8">
                免费开始使用
                <ArrowRight className="ml-2 h-5 w-5" />
              </Button>
            </Link>
            <Link href="/dashboard">
              <Button size="lg" variant="outline" className="text-lg px-8">
                查看演示
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* 功能特性 */}
      <section className="py-20 bg-gray-50">
        <div className="container mx-auto px-4">
          <h2 className="text-3xl font-bold text-center mb-12">核心功能</h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <Card>
              <CardHeader>
                <FileText className="h-10 w-10 text-primary mb-2" />
                <CardTitle>招标文件解析</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription>
                  支持PDF/Word/Excel/PPT等多种格式，自动提取关键信息
                </CardDescription>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <MessageSquare className="h-10 w-10 text-primary mb-2" />
                <CardTitle>智能问答</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription>
                  基于RAG技术，精准理解招标文件，生成专业回答
                </CardDescription>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <Database className="h-10 w-10 text-primary mb-2" />
                <CardTitle>知识库管理</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription>
                  构建企业专属知识库，积累投标经验，持续优化
                </CardDescription>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <Layout className="h-10 w-10 text-primary mb-2" />
                <CardTitle>模板库</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription>
                  丰富的投标模板库，快速创建标准化的投标文档
                </CardDescription>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* 页脚 */}
      <footer className="py-8 border-t">
        <div className="container mx-auto px-4 text-center text-muted-foreground">
          <p>&copy; 2024 BidMaster AI. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
