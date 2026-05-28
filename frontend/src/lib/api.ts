/**
 * MeetMind API Client
 * Typed axios wrapper for all backend endpoints.
 */

import axios, { AxiosInstance } from 'axios';

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  '/api/v1';

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // ─── Request Interceptor ────────────────────────────────────────────────
    // Attach token ONLY to protected routes
    this.client.interceptors.request.use((config) => {
      const token = this.getAccessToken();

      const publicRoutes = [
        '/auth/login',
        '/auth/register',
        '/auth/refresh',
        '/auth/google',
      ];

      const isPublicRoute = publicRoutes.some((route) =>
        config.url?.includes(route)
      );

      if (token && !isPublicRoute) {
        config.headers.Authorization = `Bearer ${token}`;
      }

      return config;
    });

    // ─── Response Interceptor ───────────────────────────────────────────────
    // Auto refresh token on 401
    this.client.interceptors.response.use(
      (res) => res,
      async (error) => {
        const original = error.config;

        // Prevent retry loops
        if (
          error.response?.status === 401 &&
          !original._retry &&
          !original.url?.includes('/auth/refresh')
        ) {
          original._retry = true;

          try {
            const refreshToken = this.getRefreshToken();

            if (!refreshToken) {
              throw new Error('No refresh token');
            }

            const res = await axios.post(`${API_BASE}/auth/refresh`, {
              refresh_token: refreshToken,
            });

            const { access_token, refresh_token } = res.data;

            this.setTokens(access_token, refresh_token);

            original.headers.Authorization = `Bearer ${access_token}`;

            return this.client(original);
          } catch (refreshError) {
            this.clearTokens();

            // Avoid redirect loop during SSR
            if (typeof window !== 'undefined') {
              window.location.href = '/auth/login';
            }

            return Promise.reject(refreshError);
          }
        }

        return Promise.reject(error);
      }
    );
  }

  // ─── Token Helpers ────────────────────────────────────────────────────────

  getAccessToken = () =>
    typeof window !== 'undefined'
      ? localStorage.getItem('mm_access_token')
      : null;

  getRefreshToken = () =>
    typeof window !== 'undefined'
      ? localStorage.getItem('mm_refresh_token')
      : null;

  setTokens = (access: string, refresh: string) => {
    localStorage.setItem('mm_access_token', access);
    localStorage.setItem('mm_refresh_token', refresh);
  };

  clearTokens = () => {
    localStorage.removeItem('mm_access_token');
    localStorage.removeItem('mm_refresh_token');
  };

  // ─── Auth ────────────────────────────────────────────────────────────────

  auth = {
    register: (data: {
      email: string;
      password: string;
      full_name: string;
      org_name: string;
    }) => this.client.post('/auth/register', data),

    login: (data: { email: string; password: string }) =>
      this.client.post('/auth/login', data),

    logout: (refresh_token: string) =>
      this.client.post('/auth/logout', { refresh_token }),

    me: () => this.client.get('/auth/me'),

    googleUrl: () => `${API_BASE}/auth/google`,
  };

  // ─── Meetings ────────────────────────────────────────────────────────────

  meetings = {
    create: (data: any) => this.client.post('/meetings', data),

    list: (params?: any) =>
      this.client.get('/meetings', { params }),

    get: (id: string) =>
      this.client.get(`/meetings/${id}`),

    update: (id: string, data: any) =>
      this.client.patch(`/meetings/${id}`, data),

    delete: (id: string) =>
      this.client.delete(`/meetings/${id}`),

    transcript: (id: string) =>
      this.client.get(`/meetings/${id}/transcript`),

    tasks: (id: string) =>
      this.client.get(`/meetings/${id}/tasks`),

    reprocess: (id: string) =>
      this.client.post(`/meetings/${id}/reprocess`),

    similar: (id: string) =>
      this.client.get(`/search/meetings/${id}/similar`),

    schedule: (data: any) =>
      this.client.post('/meetings/schedule', data),

    scheduleList: () =>
      this.client.get('/meetings/schedule/list'),
  };

  // ─── AI & Chat ───────────────────────────────────────────────────────────

  chat = {
    conversations: () =>
      this.client.get('/chat/conversations'),

    messages: (conversationId: string) =>
      this.client.get(
        `/chat/conversations/${conversationId}/messages`
      ),

    deleteConversation: (id: string) =>
      this.client.delete(`/chat/conversations/${id}`),

    sendStreamUrl: () => `${API_BASE}/chat/send`,
  };

  // ─── Search ──────────────────────────────────────────────────────────────

  search = {
    semantic: (data: any) =>
      this.client.post('/search', data),

    transcripts: (params: any) =>
      this.client.get('/search/transcripts', { params }),
  };

  // ─── Analytics ───────────────────────────────────────────────────────────

  analytics = {
    overview: (days?: number) =>
      this.client.get('/analytics/overview', {
        params: { days },
      }),

    timeline: (days?: number) =>
      this.client.get('/analytics/timeline', {
        params: { days },
      }),

    recurringIssues: () =>
      this.client.get('/analytics/recurring-issues'),

    report: (params?: any) =>
      this.client.post('/reports/generate', null, {
        params,
      }),
  };

  // ─── Tasks ───────────────────────────────────────────────────────────────

  tasks = {
    list: (params?: any) =>
      this.client.get('/tasks', { params }),

    create: (data: any) =>
      this.client.post('/tasks', data),

    update: (id: string, data: any) =>
      this.client.patch(`/tasks/${id}`, data),
  };

  // ─── Organization ────────────────────────────────────────────────────────

  org = {
    get: () =>
      this.client.get('/org'),

    update: (data: any) =>
      this.client.patch('/org', data),

    members: () =>
      this.client.get('/org/members'),

    workspaces: () =>
      this.client.get('/workspaces'),

    createWorkspace: (data: any) =>
      this.client.post('/workspaces', data),

    automations: () =>
      this.client.get('/automations'),

    createAutomation: (data: any) =>
      this.client.post('/automations', data),

    updateAutomation: (id: string, data: any) =>
      this.client.patch(`/automations/${id}`, data),

    deleteAutomation: (id: string) =>
      this.client.delete(`/automations/${id}`),
  };

  // ─── Billing ─────────────────────────────────────────────────────────────

  billing = {
    features: () =>
      this.client.get('/billing/features'),

    checkout: (data: any) =>
      this.client.post('/billing/checkout', data),

    portal: (return_url: string) =>
      this.client.post('/billing/portal', null, {
        params: { return_url },
      }),
  };
}

export const api = new ApiClient();

// ─── Streaming Chat Helper ────────────────────────────────────────────────

export async function streamChat(
  message: string,
  conversationId: string | null,
  meetingId: string | null,
  onChunk: (text: string) => void,
  onDone: () => void
) {
  const token = api.getAccessToken();

  const response = await fetch(`${API_BASE}/chat/send`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
      meeting_id: meetingId,
      context_type: meetingId ? 'meeting' : 'general',
    }),
  });

  if (!response.ok) {
    throw new Error('Chat request failed');
  }

  const reader = response.body!.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { value, done } = await reader.read();

    if (done) break;

    const chunk = decoder.decode(value);

    const lines = chunk.split('\n');

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = line.slice(6);

        if (data === '[DONE]') {
          onDone();
        } else {
          onChunk(data);
        }
      }
    }
  }
}