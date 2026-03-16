'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Settings, Check, AlertCircle, Loader2 } from 'lucide-react';
import { settingsApi } from '@/lib/api-settings';

const AI_PROVIDERS = [
  { value: 'openai', label: 'OpenAI', models: ['gpt-4', 'gpt-4-turbo', 'gpt-3.5-turbo'], baseUrl: 'https://api.openai.com/v1' },
  { value: 'deepseek', label: 'DeepSeek', models: ['deepseek-chat'], baseUrl: 'https://api.deepseek.com/v1' },
  { value: 'kimi', label: 'Kimi (Moonshot)', models: ['moonshot-v1-8k', 'moonshot-v1-32k', 'moonshot-v1-128k'], baseUrl: 'https://api.moonshot.cn/v1' },
];

export default function SettingsPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);
  
  const [config, setConfig] = useState({
    provider: 'openai',
    api_key: '',
    model: 'gpt-4',
    base_url: '',
    temperature: 0.7,
    max_tokens: 4000,
  });

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      router.push('/login');
      return;
    }

    const fetchConfig = async () => {
      try {
        const response = await settingsApi.getAIConfig();
        setConfig({
          provider: response.data.provider,
          api_key: '',
          model: response.data.model,
          base_url: response.data.base_url || '',
          temperature: response.data.temperature,
          max_tokens: response.data.max_tokens,
        });
      } catch (error) {
        console.error('Failed to fetch config:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchConfig();
  }, [router]);

  const handleProviderChange = (provider: string) => {
    const providerInfo = AI_PROVIDERS.find(p => p.value === provider);
    setConfig({
      ...config,
      provider,
      model: providerInfo?.models[0] || 'gpt-4',
      base_url: providerInfo?.baseUrl || '',
    });
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    
    try {
      const response = await settingsApi.testAIConfig({
        provider: config.provider,
        api_key: config.api_key,
        model: config.model,
        base_url: config.base_url || undefined,
      });
      setTestResult(response.data);
    } catch (error: any) {
      setTestResult({
        success: false,
        message: error.response?.data?.detail || '测试失败'
      });
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.updateAIConfig({
        provider: config.provider,
        api_key: config.api_key,
        model: config.model,
        base_url: config.base_url || undefined,
        temperature: config.temperature,
        max_tokens: config.max_tokens,
      });
      setTestResult({ success: true, message: '配置已保存' });
    } catch (error: any) {
      setTestResult({
        success: false,
        message: error.response?.data?.detail || '保存失败'
      });
    } finally {
      setSaving(false);
    }
  };

  const selectedProvider = AI_PROVIDERS.find(p => p.value === config.provider);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b sticky top-0 z-50">
        <div className="container mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Link href="/dashboard" className="flex items-center space-x-2">
              <span className="text-xl font-bold">BidMaster AI</span>
            </Link>
          </div>
          <nav className="flex items-center space-x-4">
            <Link href="/dashboard">
              <Button variant="ghost">仪表盘</Button>
            </Link>
            <Link href="/projects">
              <Button variant="ghost">项目</Button>
            </Link>
            <Link href="/knowledge">
              <Button variant="ghost">知识库</Button>
            </Link>
          </nav>
        </div>
      </header>

      <main className="container mx-auto px-4 py-8">
        <div className="max-w-2xl mx-auto">
          <div className="mb-8">
            <h1 className="text-3xl font-bold flex items-center">
              <Settings className="h-8 w-8 mr-3" />
              AI模型设置
            </h1>
            <p className="text-muted-foreground mt-2">配置您使用的AI模型</p>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>AI模型配置</CardTitle>
              <CardDescription>
                选择您想使用的AI服务提供商和模型
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* AI提供商 */}
              <div className="space-y-2">
                <Label>AI提供商</Label>
                <div className="grid grid-cols-3 gap-4">
                  {AI_PROVIDERS.map((provider) => (
                    <Button
                      key={provider.value}
                      variant={config.provider === provider.value ? 'default' : 'outline'}
                      className="w-full"
                      onClick={() => handleProviderChange(provider.value)}
                    >
                      {provider.label}
                    </Button>
                  ))}
                </div>
              </div>

              {/* API Key */}
              <div className="space-y-2">
                <Label htmlFor="api_key">API Key</Label>
                <Input
                  id="api_key"
                  type="password"
                  placeholder="请输入API Key"
                  value={config.api_key}
                  onChange={(e) => setConfig({ ...config, api_key: e.target.value })}
                />
                <p className="text-sm text-muted-foreground">
                  {selectedProvider?.label} API密钥，可在官网获取
                </p>
              </div>

              {/* 模型选择 */}
              <div className="space-y-2">
                <Label htmlFor="model">模型</Label>
                <select
                  id="model"
                  className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  value={config.model}
                  onChange={(e) => setConfig({ ...config, model: e.target.value })}
                >
                  {selectedProvider?.models.map((model) => (
                    <option key={model} value={model}>
                      {model}
                    </option>
                  ))}
                </select>
              </div>

              {/* Base URL */}
              <div className="space-y-2">
                <Label htmlFor="base_url">API地址（可选）</Label>
                <Input
                  id="base_url"
                  placeholder={selectedProvider?.baseUrl}
                  value={config.base_url}
                  onChange={(e) => setConfig({ ...config, base_url: e.target.value })}
                />
                <p className="text-sm text-muted-foreground">
                  留空使用默认地址：{selectedProvider?.baseUrl}
                </p>
              </div>

              {/* 高级设置 */}
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="temperature">Temperature</Label>
                  <Input
                    id="temperature"
                    type="number"
                    step="0.1"
                    min="0"
                    max="2"
                    value={config.temperature}
                    onChange={(e) => setConfig({ ...config, temperature: parseFloat(e.target.value) })}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="max_tokens">最大Token数</Label>
                  <Input
                    id="max_tokens"
                    type="number"
                    min="100"
                    max="128000"
                    value={config.max_tokens}
                    onChange={(e) => setConfig({ ...config, max_tokens: parseInt(e.target.value) })}
                  />
                </div>
              </div>

              {/* 测试结果 */}
              {testResult && (
                <div className={`p-4 rounded-lg flex items-center gap-2 ${
                  testResult.success ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-800'
                }`}>
                  {testResult.success ? (
                    <Check className="h-5 w-5" />
                  ) : (
                    <AlertCircle className="h-5 w-5" />
                  )}
                  {testResult.message}
                </div>
              )}

              {/* 按钮组 */}
              <div className="flex gap-4">
                <Button
                  variant="outline"
                  onClick={handleTest}
                  disabled={testing || !config.api_key}
                >
                  {testing && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                  测试连接
                </Button>
                <Button
                  onClick={handleSave}
                  disabled={saving || !config.api_key}
                >
                  {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                  保存配置
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
