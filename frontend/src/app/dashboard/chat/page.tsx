'use client';

import { useEffect, useState, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import {
  MessageSquare, Plus, Trash2, Loader2, Zap,
  Search, Brain, ChevronRight, Sparkles,
} from 'lucide-react';
import { api, streamChat } from '@/lib/api';
import { useChatStore } from '@/store';
import { cn, relativeTime } from '@/lib/utils';
import toast from 'react-hot-toast';

const SUGGESTED_PROMPTS = [
  { text: 'What decisions were made last week?', icon: '🎯' },
  { text: 'Show me recurring blockers across recent meetings', icon: '🚧' },
  { text: 'Who has the most open action items?', icon: '✅' },
  { text: 'Summarize our product roadmap discussions', icon: '🗺️' },
  { text: 'What technical debt was mentioned?', icon: '⚙️' },
  { text: 'Which meetings had low effectiveness scores?', icon: '📊' },
];

export default function ChatPage() {
  const {
    conversations, messages, activeConversationId, isStreaming,
    setConversations, setActiveConversation, setMessages,
    addMessage, updateLastMessage, setStreaming,
  } = useChatStore();
  const [input, setInput] = useState('');
  const [loadingConvos, setLoadingConvos] = useState(true);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.chat.conversations()
      .then((r) => setConversations(r.data))
      .catch(() => {})
      .finally(() => setLoadingConvos(false));
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const loadConversation = async (id: string) => {
    setActiveConversation(id);
    try {
      const res = await api.chat.messages(id);
      setMessages(res.data);
    } catch {
      toast.error('Failed to load conversation');
    }
  };

  const sendMessage = async (text?: string) => {
    const query = (text || input).trim();
    if (!query || isStreaming) return;
    setInput('');
    inputRef.current?.focus();

    const userMsg = {
      id: Date.now().toString(),
      role: 'user' as const,
      content: query,
      created_at: new Date().toISOString(),
    };
    const assistantMsg = {
      id: (Date.now() + 1).toString(),
      role: 'assistant' as const,
      content: '',
      created_at: new Date().toISOString(),
      isStreaming: true,
    };
    addMessage(userMsg);
    addMessage(assistantMsg);
    setStreaming(true);

    let full = '';
    try {
      await streamChat(
        query,
        activeConversationId,
        null,
        (chunk) => {
          full += chunk;
          updateLastMessage(full);
        },
        async () => {
          updateLastMessage(full);
          setStreaming(false);
          // Refresh conversations list to show new one
          const res = await api.chat.conversations();
          setConversations(res.data);
        }
      );
    } catch {
      toast.error('Chat failed');
      setStreaming(false);
    }
  };

  const deleteConversation = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.chat.deleteConversation(id);
      setConversations(conversations.filter((c) => c.id !== id));
      if (activeConversationId === id) {
        setActiveConversation(null);
        setMessages([]);
      }
    } catch {
      toast.error('Failed to delete');
    }
  };

  const newChat = () => {
    setActiveConversation(null);
    setMessages([]);
    inputRef.current?.focus();
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Sidebar */}
      <div className="w-64 flex-shrink-0 border-r border-[var(--border-subtle)] flex flex-col bg-surface-1">
        <div className="p-4 border-b border-[var(--border-subtle)]">
          <button onClick={newChat} className="btn-primary w-full justify-center text-sm py-2">
            <Plus className="w-4 h-4" /> New Chat
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {loadingConvos ? (
            <div className="space-y-2 p-2">
              {[...Array(4)].map((_, i) => <div key={i} className="h-12 skeleton rounded-xl" />)}
            </div>
          ) : conversations.length === 0 ? (
            <div className="p-4 text-center">
              <p className="text-xs text-slate-500">No conversations yet</p>
            </div>
          ) : (
            conversations.map((c) => (
              <motion.div
                key={c.id}
                whileTap={{ scale: 0.99 }}
                onClick={() => loadConversation(c.id)}
                className={cn(
                  'group flex items-center gap-2 px-3 py-2.5 rounded-xl cursor-pointer transition-all duration-150',
                  activeConversationId === c.id
                    ? 'bg-midnight-600/25 border border-midnight-600/30'
                    : 'hover:bg-surface-3'
                )}
              >
                <MessageSquare className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-slate-300 truncate">
                    {c.title || 'New conversation'}
                  </p>
                  <p className="text-[10px] text-slate-600">{relativeTime(c.updated_at)}</p>
                </div>
                <button
                  onClick={(e) => deleteConversation(c.id, e)}
                  className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400 transition-all"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </motion.div>
            ))
          )}
        </div>
      </div>

      {/* Chat area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="flex-shrink-0 px-6 py-4 border-b border-[var(--border-subtle)] flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-midnight-600/30 flex items-center justify-center">
            <Brain className="w-4 h-4 text-violet-400" />
          </div>
          <div>
            <h1 className="font-semibold text-slate-200 text-sm">AI Meeting Intelligence</h1>
            <p className="text-xs text-slate-500">Ask questions about all your meetings</p>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4 max-w-3xl mx-auto w-full">
          {messages.length === 0 ? (
            <div className="py-12 flex flex-col items-center text-center">
              <div className="w-16 h-16 rounded-3xl bg-midnight-600/20 flex items-center justify-center mb-5">
                <Sparkles className="w-8 h-8 text-violet-400" />
              </div>
              <h2 className="text-xl font-bold text-slate-100 mb-2">Ask MeetMind anything</h2>
              <p className="text-slate-400 text-sm mb-8 max-w-sm">
                I have full context of all your organization's meetings, decisions, and action items.
              </p>
              <div className="grid grid-cols-2 gap-3 w-full max-w-xl">
                {SUGGESTED_PROMPTS.map((p) => (
                  <button
                    key={p.text}
                    onClick={() => sendMessage(p.text)}
                    className="card-hover p-3 text-left flex items-start gap-3 cursor-pointer"
                  >
                    <span className="text-lg flex-shrink-0">{p.icon}</span>
                    <span className="text-xs text-slate-300">{p.text}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <AnimatePresence initial={false}>
              {messages.map((msg) => (
                <motion.div
                  key={msg.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={cn('flex gap-3', msg.role === 'user' ? 'justify-end' : 'justify-start')}
                >
                  {msg.role === 'assistant' && (
                    <div className="w-8 h-8 rounded-xl bg-midnight-600 flex items-center justify-center flex-shrink-0 mt-1">
                      <Zap className="w-4 h-4 text-white" />
                    </div>
                  )}
                  <div className={cn(
                    'max-w-[85%] rounded-2xl px-4 py-3',
                    msg.role === 'user'
                      ? 'bg-midnight-600 text-white rounded-br-sm text-sm'
                      : 'bg-surface-2 border border-[var(--border-subtle)] text-slate-200 rounded-bl-sm'
                  )}>
                    {msg.role === 'assistant' ? (
                      <div className="markdown-body text-sm">
                        <ReactMarkdown>{msg.content || (msg.isStreaming ? '▋' : '')}</ReactMarkdown>
                      </div>
                    ) : (
                      <span>{msg.content}</span>
                    )}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-surface-5 space-y-1">
                        <p className="text-[10px] text-slate-500 font-medium">Sources:</p>
                        {msg.sources.slice(0, 3).map((s: any, i: number) => (
                          <div key={i} className="text-[10px] text-violet-400 truncate">
                            📋 {s.meeting_title || 'Meeting'}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* Input */}
        <div className="flex-shrink-0 border-t border-[var(--border-subtle)] p-4 max-w-3xl mx-auto w-full">
          <div className="flex gap-3 items-center">
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && sendMessage()}
              placeholder="Ask about decisions, action items, trends, blockers…"
              className="input-base flex-1"
              disabled={isStreaming}
            />
            <button
              onClick={() => sendMessage()}
              disabled={!input.trim() || isStreaming}
              className="btn-primary px-4 py-2.5 flex-shrink-0 disabled:opacity-50"
            >
              {isStreaming
                ? <Loader2 className="w-4 h-4 animate-spin" />
                : <ChevronRight className="w-4 h-4" />
              }
            </button>
          </div>
          <p className="text-[10px] text-slate-600 mt-2 text-center">
            Searches across all meetings · Uses RAG for accurate answers
          </p>
        </div>
      </div>
    </div>
  );
}
