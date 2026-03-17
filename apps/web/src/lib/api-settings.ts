import { apiClient } from './api'

// Settings API
export const settingsApi = {
  getAIConfig: () => apiClient.get('/api/v1/settings/ai'),
  updateAIConfig: (data: {
    provider: string
    api_key: string
    model: string
    base_url?: string
    temperature?: number
    max_tokens?: number
  }) => apiClient.put('/api/v1/settings/ai', data),
  deleteAIConfig: () => apiClient.delete('/api/v1/settings/ai'),
  testAIConfig: (data: { provider: string; api_key: string; model: string; base_url?: string }) =>
    apiClient.post('/api/v1/settings/ai/test', data),
}
