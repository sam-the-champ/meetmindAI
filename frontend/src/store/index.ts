/**
 * MeetMind Global State — Zustand stores
 */

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { api } from '@/lib/api';

// ─── Types ────────────────────────────────────────────────────────────────────

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  timezone: string;
  is_verified: boolean;
  created_at: string;
}

export interface Org {
  id: string;
  name: string;
  slug: string;
  subscription_tier: 'free' | 'pro' | 'enterprise';
  subscription_status: string;
  meeting_minutes_used: number;
}

export interface Meeting {
  id: string;
  title: string | null;
  platform: string;
  meeting_url: string;
  status: string;
  meeting_type: string;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number | null;
  short_summary: string | null;
  summary: string | null;
  key_topics: string[] | null;
  action_items: any[] | null;
  decisions: any[] | null;
  blockers: any[] | null;
  sentiment_score: number | null;
  engagement_score: number | null;
  effectiveness_score: number | null;
  speaker_stats: any | null;
  participant_count?: number;
  created_at: string;
}

// ─── Auth Store ───────────────────────────────────────────────────────────────

interface AuthState {
  user: User | null;
  org: Org | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  setUser: (user: User) => void;
  setOrg: (org: Org) => void;
  logout: () => void;
  fetchMe: () => Promise<void>;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      org: null,
      isLoading: false,
      isAuthenticated: false,

      setUser: (user) => set({ user, isAuthenticated: true }),
      setOrg: (org) => set({ org }),

      logout: () => {
        const refreshToken = api.getRefreshToken();
        if (refreshToken) api.auth.logout(refreshToken).catch(() => {});
        api.clearTokens();
        set({ user: null, org: null, isAuthenticated: false });
      },

      fetchMe: async () => {
        set({ isLoading: true });
        try {
          const [userRes, orgRes] = await Promise.all([
            api.auth.me(),
            api.org.get(),
          ]);
          set({
            user: userRes.data,
            org: orgRes.data,
            isAuthenticated: true,
            isLoading: false,
          });
        } catch {
          set({ isLoading: false, isAuthenticated: false });
        }
      },
    }),
    {
      name: 'mm-auth',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ user: state.user, org: state.org }),
    }
  )
);

// ─── Meetings Store ───────────────────────────────────────────────────────────

interface MeetingsState {
  meetings: Meeting[];
  currentMeeting: Meeting | null;
  isLoading: boolean;
  total: number;
  page: number;
  setMeetings: (meetings: Meeting[], total?: number) => void;
  setCurrentMeeting: (m: Meeting | null) => void;
  updateMeeting: (id: string, updates: Partial<Meeting>) => void;
  removeMeeting: (id: string) => void;
  setLoading: (v: boolean) => void;
}

export const useMeetingsStore = create<MeetingsState>((set) => ({
  meetings: [],
  currentMeeting: null,
  isLoading: false,
  total: 0,
  page: 1,
  setMeetings: (meetings, total = 0) => set({ meetings, total }),
  setCurrentMeeting: (m) => set({ currentMeeting: m }),
  updateMeeting: (id, updates) =>
    set((state) => ({
      meetings: state.meetings.map((m) =>
        m.id === id ? { ...m, ...updates } : m
      ),
      currentMeeting:
        state.currentMeeting?.id === id
          ? { ...state.currentMeeting, ...updates }
          : state.currentMeeting,
    })),
  removeMeeting: (id) =>
    set((state) => ({
      meetings: state.meetings.filter((m) => m.id !== id),
    })),
  setLoading: (v) => set({ isLoading: v }),
}));

// ─── Chat Store ───────────────────────────────────────────────────────────────

export interface ChatMsg {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: any[];
  created_at: string;
  isStreaming?: boolean;
}

export interface Conversation {
  id: string;
  title: string | null;
  context_type: string;
  meeting_id: string | null;
  message_count: number;
  updated_at: string;
}

interface ChatState {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: ChatMsg[];
  isStreaming: boolean;
  setConversations: (c: Conversation[]) => void;
  setActiveConversation: (id: string | null) => void;
  setMessages: (msgs: ChatMsg[]) => void;
  addMessage: (msg: ChatMsg) => void;
  updateLastMessage: (content: string) => void;
  setStreaming: (v: boolean) => void;
}

export const useChatStore = create<ChatState>((set) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  isStreaming: false,
  setConversations: (c) => set({ conversations: c }),
  setActiveConversation: (id) => set({ activeConversationId: id, messages: [] }),
  setMessages: (msgs) => set({ messages: msgs }),
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  updateLastMessage: (content) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length > 0) msgs[msgs.length - 1].content = content;
      return { messages: msgs };
    }),
  setStreaming: (v) => set({ isStreaming: v }),
}));

// ─── UI Store ─────────────────────────────────────────────────────────────────

interface UIState {
  sidebarOpen: boolean;
  theme: 'dark' | 'light';
  toggleSidebar: () => void;
  setSidebar: (v: boolean) => void;
  setTheme: (t: 'dark' | 'light') => void;
}

export const useUIStore = create<UIState>()(
  persist(
    (set) => ({
      sidebarOpen: true,
      theme: 'dark',
      toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
      setSidebar: (v) => set({ sidebarOpen: v }),
      setTheme: (t) => set({ theme: t }),
    }),
    { name: 'mm-ui' }
  )
);
