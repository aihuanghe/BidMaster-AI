import axios from 'axios'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器 - 添加Token
apiClient.interceptors.request.use(
  (config) => {
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('access_token')
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
    }
    return config
  },
  (error) => Promise.reject(error)
)

// 响应拦截器 - 处理错误
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      if (typeof window !== 'undefined') {
        localStorage.removeItem('access_token')
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

// Auth API
export const authApi = {
  login: (username: string, password: string) => {
    const formData = new URLSearchParams()
    formData.append('username', username)
    formData.append('password', password)
    return apiClient.post('/api/v1/auth/login', formData.toString(), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
  },
  register: (data: { email: string; username: string; password: string; full_name?: string }) =>
    apiClient.post('/api/v1/auth/register', data),
  getMe: () => apiClient.get('/api/v1/auth/me'),
}

// Tenders API
export const tendersApi = {
  list: (params?: { page?: number; page_size?: number; status?: string; search?: string }) =>
    apiClient.get('/api/v1/tenders', { params }),
  get: (id: string) => apiClient.get(`/api/v1/tenders/${id}`),
  create: (data: any) => apiClient.post('/api/v1/tenders', data),
  update: (id: string, data: any) => apiClient.put(`/api/v1/tenders/${id}`, data),
  delete: (id: string) => apiClient.delete(`/api/v1/tenders/${id}`),
  getSections: (tenderId: string) => apiClient.get(`/api/v1/tenders/${tenderId}/sections`),
  createSection: (tenderId: string, data: any) =>
    apiClient.post(`/api/v1/tenders/${tenderId}/sections`, data),
  updateSection: (tenderId: string, sectionId: string, data: any) =>
    apiClient.put(`/api/v1/tenders/${tenderId}/sections/${sectionId}`, data),
  deleteSection: (tenderId: string, sectionId: string) =>
    apiClient.delete(`/api/v1/tenders/${tenderId}/sections/${sectionId}`),
}

// Knowledge API
export const knowledgeApi = {
  list: (params?: {
    page?: number
    page_size?: number
    type?: string
    status?: string
    search?: string
  }) => apiClient.get('/api/v1/knowledge', { params }),
  get: (id: string) => apiClient.get(`/api/v1/knowledge/${id}`),
  create: (data: any) => apiClient.post('/api/v1/knowledge', data),
  update: (id: string, data: any) => apiClient.put(`/api/v1/knowledge/${id}`, data),
  delete: (id: string) => apiClient.delete(`/api/v1/knowledge/${id}`),
  search: (query: string, topK?: number) =>
    apiClient.post('/api/v1/knowledge/search', { query, top_k: topK || 5 }),
  upload: (formData: FormData) =>
    apiClient.post('/api/v1/knowledge/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
}

// Chat API
export const chatApi = {
  listConversations: (params?: { tender_id?: string; page?: number; page_size?: number }) =>
    apiClient.get('/api/v1/chat', { params }),
  getConversation: (id: string) => apiClient.get(`/api/v1/chat/${id}`),
  createConversation: (data: { tender_id: string; title: string }) =>
    apiClient.post('/api/v1/chat', data),
  deleteConversation: (id: string) => apiClient.delete(`/api/v1/chat/${id}`),
  sendMessage: (conversationId: string, content: string) =>
    apiClient.post(`/api/v1/chat/${conversationId}/messages`, { content }),
}

// Templates API
export const templatesApi = {
  list: (params?: { page?: number; page_size?: number; category?: string; search?: string }) =>
    apiClient.get('/api/v1/templates', { params }),
  get: (id: string) => apiClient.get(`/api/v1/templates/${id}`),
  create: (data: any) => apiClient.post('/api/v1/templates', data),
  update: (id: string, data: any) => apiClient.put(`/api/v1/templates/${id}`, data),
  delete: (id: string) => apiClient.delete(`/api/v1/templates/${id}`),
}

// Documents API
export const documentsApi = {
  list: (params?: { tender_id?: string; page?: number; page_size?: number }) =>
    apiClient.get('/api/v1/documents', { params }),
  upload: (tenderId: string, formData: FormData) =>
    apiClient.post(`/api/v1/documents/upload?tender_id=${tenderId}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  get: (id: string) => apiClient.get(`/api/v1/documents/${id}`),
  delete: (id: string) => apiClient.delete(`/api/v1/documents/${id}`),
  reparse: (id: string) => apiClient.post(`/api/v1/documents/${id}/reparse`),
}

export default apiClient
