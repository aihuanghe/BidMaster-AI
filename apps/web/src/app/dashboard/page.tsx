'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FileText, MessageSquare, Database, Layout, Plus, LogOut, Settings } from 'lucide-react';
import { tendersApi, knowledgeApi, chatApi, templatesApi } from '@/lib/api';

export default function DashboardPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    totalTenders: 0,
    activeTenders: 0,
    totalKnowledge: 0,
    totalConversations: 0,
  });

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      router.push('/login');
      return;
    }

    const fetchData = async () => {
      try {
        const [tendersRes, knowledgeRes, chatRes] = await Promise.all([
          tendersApi.list({ page_size: 1 }),
          knowledgeApi.list({ page_size: 1 }),
          chatApi.listConversations({ page_size: 1 }),
        ]);

        setStats({
          totalTenders: tendersRes.data.total || 0,
          activeTenders: tendersRes.data.items?.filter((t: any) => t.status === 'in_progress').length || 0,
          totalKnowledge: knowledgeRes.data.total || 0,
          totalConversations: chatRes.data.total || 0,
        });
      } catch (error) {
        console.error('Failed to fetch stats:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [router]);

  const handleLogout = () => {
    localStorage.removeItem('access_token');
    router.push('/login');
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto"></div>
          <p className="mt-4 text-muted-foreground">加载中...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* 导航栏 */}
      <header className="bg-white border-b sticky top-0 z-50">
        <div className="container mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Link href="/dashboard" className="flex items-center space-x-2">
              <span className="text-xl font-bold">BidMaster AI</span>
            </Link>
          </div>
          <nav className="flex items-center space-x-4">
            <Link href="/projects">
              <Button variant="ghost">项目</Button>
            </Link>
            <Link href="/knowledge">
              <Button variant="ghost">知识库</Button>
            </Link>
            <Link href="/templates">
              <Button variant="ghost">模板</Button>
            </Link>
            <Link href="/settings">
              <Button variant="ghost">
                <Settings className="h-4 w-4 mr-2" />
                设置
              </Button>
            </Link>
            <Button variant="outline" onClick={handleLogout}>
              <LogOut className="h-4 w-4 mr-2" />
              退出
            </Button>
          </nav>
        </div>
      </header>

      {/* 主内容 */}
      <main className="container mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold">仪表盘</h1>
          <p className="text-muted-foreground mt-2">欢迎使用投标文件辅助编写工具</p>
        </div>

        {/* 统计卡片 */}
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">招标项目</CardTitle>
              <FileText className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.totalTenders}</div>
              <p className="text-xs text-muted-foreground">
                {stats.activeTenders} 个进行中
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">知识库条目</CardTitle>
              <Database className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.totalKnowledge}</div>
              <p className="text-xs text-muted-foreground">条知识条目</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">对话会话</CardTitle>
              <MessageSquare className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.totalConversations}</div>
              <p className="text-xs text-muted-foreground">次对话</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">模板数量</CardTitle>
              <Layout className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">-</div>
              <p className="text-xs text-muted-foreground">个可用模板</p>
            </CardContent>
          </Card>
        </div>

        {/* 快捷操作 */}
        <div className="grid md:grid-cols-3 gap-6">
          <Card className="hover:shadow-lg transition-shadow">
            <CardHeader>
              <CardTitle className="flex items-center">
                <Plus className="h-5 w-5 mr-2" />
                创建新项目
              </CardTitle>
              <CardDescription>创建新的招标项目开始编写投标文件</CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/projects/new">
                <Button className="w-full">新建项目</Button>
              </Link>
            </CardContent>
          </Card>
          <Card className="hover:shadow-lg transition-shadow">
            <CardHeader>
              <CardTitle className="flex items-center">
                <Database className="h-5 w-5 mr-2" />
                管理知识库
              </CardTitle>
              <CardDescription>上传和管理知识库文档</CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/knowledge">
                <Button className="w-full" variant="outline">查看知识库</Button>
              </Link>
            </CardContent>
          </Card>
          <Card className="hover:shadow-lg transition-shadow">
            <CardHeader>
              <CardTitle className="flex items-center">
                <Layout className="h-5 w-5 mr-2" />
                模板管理
              </CardTitle>
              <CardDescription>浏览和使用投标文件模板</CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/templates">
                <Button className="w-full" variant="outline">查看模板</Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
