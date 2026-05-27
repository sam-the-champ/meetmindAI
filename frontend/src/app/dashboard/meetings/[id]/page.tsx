'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import {
  ArrowLeft, Clock, Users, Mic, MessageSquare, CheckSquare,
  AlertCircle, Lightbulb, TrendingUp, Copy, Download,
  ChevronDown, ChevronUp, Play, Pause, Volume2,
  RefreshCw, ExternalLink, Loader2, Zap, Target,
  BarChart2, BookOpen, Calendar,
} from 'lucide-react';
import { api, streamChat } from '@/lib/api';
import { useMeetingSocket } from '@/hooks/useWebSocket';
import {
  cn, formatDuration, formatDateTime, scoreColor, scoreBg,
  statusBadge, speakerColor, formatTimestamp, priorityColor,
} from '@/lib/utils';
import toast from 'react-hot-toast';

type Tab = 'summary' | 'transcript' | 'actions' | 'insights' | 'chat';

export default function MeetingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [meeting, setMeeting] = useState<any>(null);
  const [transcript, setTranscript] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<Tab>('summary');
  const [liveTranscript, setLiveTranscript] = useState<any[]>([]);

  // Chat state
  const [chatInput, setChatInput] = useState('');
  const [chatMessages, setChatMessages] = useState<any[]>([]);
  const [chatStreaming, setChatStreaming] = useState(false);
  const [chatConvId, setChatConvId] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // Transcript search
  const [transcriptSearch, setTranscriptSearch] = useState('');
  const [expandedSpeakers, setExpandedSpeakers] = useState<Record<string, boolean>>({});

  useEffect(() => {
    async function load() {
      try {
        const [meetRes, transcriptRes, tasksRes] = await Promise.all([
          api.meetings.get(id),
          api.meetings.transcript(id),
          api.meetings.tasks(id),
        ]);
        setMeeting(meetRes.data);
        setTranscript(transcriptRes.data);
        setTasks(tasksRes.data);
        if (meetRes.data.status === 'live') setActiveTab('transcript');
      } catch {
        toast.error('Failed to load meeting');
        router.push('/dashboard/meetings');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [id]);

  // Live WebSocket for active meetings
  const handleLiveEvent = useCallback((event: any) => {
    switch (event.type) {
      case 'transcript_segment':
        setLiveTranscript((prev) => [...prev, event]);
        break;
      case 'meeting_status':
        setMeeting((prev: any) => prev ? { ...prev, status: event.status } : prev);
        if (event.status === 'completed') {
          toast.success('Meeting processing complete!');
          // Reload full data
          api.meetings.get(id).then((r) => setMeeting(r.data));
          api.meetings.transcript(id).then((r) => setTranscript(r.data));
          api.meetings.tasks(id).then((r) => setTasks(r.data));
        }
        break;
      case 'participants_update':
        setMeeting((prev: any) =>
          prev ? { ...prev, participant_count: event.participants.length } : prev
        );
        break;
    }
  }, [id]);

  useMeetingSocket(
    meeting?.status === 'live' || meeting?.status === 'joining' ? id : null,
    handleLiveEvent
  );

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  const sendChat = async () => {
    if (!chatInput.trim() || chatStreaming) return;
    const userMsg = { role: 'user', content: chatInput, id: Date.now().toString(), created_at: new Date().toISOString() };
    const assistantMsg = { role: 'assistant', content: '', id: (Date.now() + 1).toString(), created_at: new Date().toISOString(), isStreaming: true };
    setChatMessages((prev) => [...prev, userMsg, assistantMsg]);
    const query = chatInput;
    setChatInput('');
    setChatStreaming(true);

    let full = '';
    try {
      await streamChat(
        query, chatConvId, id,
        (chunk) => {
          full += chunk;
          setChatMessages((prev) => {
            const msgs = [...prev];
            msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content: full };
            return msgs;
          });
        },
        () => {
          setChatMessages((prev) => {
            const msgs = [...prev];
            msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], isStreaming: false };
            return msgs;
          });
          setChatStreaming(false);
        }
      );
    } catch {
      toast.error('Chat failed');
      setChatStreaming(false);
    }
  };

  const copyTranscript = () => {
    const text = transcript.map((s) => `[${s.speaker_name || s.speaker_label}] ${s.text}`).join('\n');
    navigator.clipboard.writeText(text);
    toast.success('Transcript copied');
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-fade-in">
        <div className="h-8 skeleton w-48 rounded-xl" />
        <div className="h-48 skeleton rounded-2xl" />
        <div className="h-96 skeleton rounded-2xl" />
      </div>
    );
  }

  if (!meeting) return null;

  const isLive = meeting.status === 'live' || meeting.status === 'joining';
  const isProcessing = meeting.status === 'processing';
  const { label: statusLabel, className: statusClass } = statusBadge(meeting.status);

  const allTranscript = [...transcript, ...liveTranscript];
  const filteredTranscript = transcriptSearch
    ? allTranscript.filter((s) => s.text.toLowerCase().includes(transcriptSearch.toLowerCase()))
    : allTranscript;

  const TABS: { id: Tab; label: string; icon: any; count?: number }[] = [
    { id: 'summary', label: 'Summary', icon: BookOpen },
    { id: 'transcript', label: 'Transcript', icon: Mic, count: allTranscript.length },
    { id: 'actions', label: 'Actions', icon: CheckSquare, count: tasks.length || meeting.action_items?.length },
    { id: 'insights', label: 'Insights', icon: TrendingUp },
    { id: 'chat', label: 'Ask AI', icon: MessageSquare },
  ];

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      {/* Top bar */}
      <div className="flex-shrink-0 border-b border-[var(--border-subtle)] bg-surface-1 px-6 py-4">
        <div className="flex items-start gap-4">
          <button onClick={() => router.push('/dashboard/meetings')} className="btn-ghost px-2 py-2 mt-0.5">
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 flex-wrap">
              <h1 className="text-xl font-bold text-slate-100 truncate">
                {meeting.title || 'Untitled Meeting'}
              </h1>
              <span className={cn('badge', statusClass)}>{statusLabel}</span>
              {isLive && <div className="live-dot" />}
            </div>
            <div className="flex items-center gap-4 mt-1.5 text-xs text-slate-500 flex-wrap">
              {meeting.started_at && (
                <span className="flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  {formatDateTime(meeting.started_at)}
                </span>
              )}
              {meeting.duration_seconds && (
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {formatDuration(meeting.duration_seconds)}
                </span>
              )}
              {meeting.participant_count > 0 && (
                <span className="flex items-center gap-1">
                  <Users className="w-3 h-3" />
                  {meeting.participant_count} participants
                </span>
              )}
              <span className="capitalize">{meeting.meeting_type?.replace(/_/g, ' ')}</span>
            </div>
          </div>

          {/* Score badges */}
          {meeting.effectiveness_score != null && (
            <div className="flex gap-2 flex-shrink-0">
              <ScorePill label="Effective" value={meeting.effectiveness_score} />
              <ScorePill label="Engaged" value={meeting.engagement_score} />
            </div>
          )}
        </div>

        {/* Processing state */}
        {isProcessing && (
          <div className="mt-3 flex items-center gap-3 bg-blue-900/20 border border-blue-700/30 rounded-xl px-4 py-2.5">
            <Loader2 className="w-4 h-4 text-blue-400 animate-spin flex-shrink-0" />
            <span className="text-sm text-blue-300">AI is analyzing your meeting transcript...</span>
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="flex-shrink-0 border-b border-[var(--border-subtle)] bg-surface-1 px-6">
        <div className="flex gap-1">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                'flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-all duration-150',
                activeTab === tab.id
                  ? 'border-violet-500 text-violet-300'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              )}
            >
              <tab.icon className="w-3.5 h-3.5" />
              {tab.label}
              {tab.count != null && tab.count > 0 && (
                <span className="ml-0.5 text-[10px] bg-surface-4 text-slate-400 px-1.5 py-0.5 rounded-full">
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-y-auto">
        <AnimatePresence mode="wait">
          {activeTab === 'summary' && (
            <SummaryTab key="summary" meeting={meeting} />
          )}
          {activeTab === 'transcript' && (
            <TranscriptTab
              key="transcript"
              segments={filteredTranscript}
              isLive={isLive}
              search={transcriptSearch}
              onSearchChange={setTranscriptSearch}
              onCopy={copyTranscript}
            />
          )}
          {activeTab === 'actions' && (
            <ActionsTab key="actions" meeting={meeting} tasks={tasks} />
          )}
          {activeTab === 'insights' && (
            <InsightsTab key="insights" meeting={meeting} />
          )}
          {activeTab === 'chat' && (
            <ChatTab
              key="chat"
              messages={chatMessages}
              input={chatInput}
              streaming={chatStreaming}
              onInputChange={setChatInput}
              onSend={sendChat}
              chatEndRef={chatEndRef}
            />
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function ScorePill({ label, value }: { label: string; value: number }) {
  return (
    <div className={cn('px-3 py-1.5 rounded-xl text-xs font-semibold border', scoreBg(value))}>
      {label}: {Math.round(value * 100)}%
    </div>
  );
}

function SummaryTab({ meeting }: { meeting: any }) {
  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }}
      className="p-6 max-w-4xl mx-auto space-y-6"
    >
      {/* Short summary */}
      {meeting.short_summary && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3">Executive Summary</h3>
          <p className="text-slate-200 leading-relaxed">{meeting.short_summary}</p>
        </div>
      )}

      {/* Full summary */}
      {meeting.summary && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3">Full Summary</h3>
          <div className="text-slate-300 leading-relaxed whitespace-pre-wrap text-sm">{meeting.summary}</div>
        </div>
      )}

      {/* Key topics */}
      {meeting.key_topics?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3">Key Topics</h3>
          <div className="flex flex-wrap gap-2">
            {meeting.key_topics.map((t: string) => (
              <span key={t} className="badge bg-violet-900/25 text-violet-300 border border-violet-800/40">
                {t}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Decisions */}
      {meeting.decisions?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3 flex items-center gap-2">
            <Target className="w-3.5 h-3.5 text-emerald-400" /> Decisions Made ({meeting.decisions.length})
          </h3>
          <div className="space-y-3">
            {meeting.decisions.map((d: any, i: number) => (
              <div key={i} className="bg-emerald-900/10 border border-emerald-800/30 rounded-xl p-4">
                <p className="text-sm font-medium text-emerald-300">{d.decision}</p>
                {d.rationale && <p className="text-xs text-slate-400 mt-1">{d.rationale}</p>}
                {d.context && (
                  <p className="text-xs text-slate-500 mt-1.5 italic border-l-2 border-emerald-700/40 pl-2">"{d.context}"</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Blockers */}
      {meeting.blockers?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3 flex items-center gap-2">
            <AlertCircle className="w-3.5 h-3.5 text-amber-400" /> Blockers ({meeting.blockers.length})
          </h3>
          <div className="space-y-2">
            {meeting.blockers.map((b: any, i: number) => (
              <div key={i} className="bg-amber-900/10 border border-amber-800/30 rounded-xl p-3 flex items-start gap-3">
                <span className={cn('badge mt-0.5 flex-shrink-0', priorityColor(b.severity))}>
                  {b.severity}
                </span>
                <div>
                  <p className="text-sm text-amber-200">{b.issue}</p>
                  {b.owner && <p className="text-xs text-slate-500 mt-0.5">Owner: {b.owner}</p>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Deadlines */}
      {meeting.deadlines?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3 flex items-center gap-2">
            <Clock className="w-3.5 h-3.5 text-rose-400" /> Deadlines
          </h3>
          <div className="space-y-2">
            {meeting.deadlines.map((d: any, i: number) => (
              <div key={i} className="flex items-start gap-3 py-2 border-b border-[var(--border-subtle)] last:border-0">
                <div className="flex-1">
                  <p className="text-sm text-slate-200">{d.item}</p>
                  {d.owner && <p className="text-xs text-slate-500 mt-0.5">{d.owner}</p>}
                </div>
                <span className="text-xs text-rose-400 font-medium flex-shrink-0">{d.date}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {!meeting.summary && !meeting.short_summary && (
        <div className="card p-10 text-center">
          <Loader2 className="w-8 h-8 text-violet-500 animate-spin mx-auto mb-3" />
          <p className="text-slate-400">AI analysis is still processing…</p>
        </div>
      )}
    </motion.div>
  );
}

function TranscriptTab({ segments, isLive, search, onSearchChange, onCopy }: any) {
  const bottomRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (isLive) bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [segments.length]);

  const groupedBySpeaker: { speaker: string; segments: any[]; startTime: number }[] = [];
  segments.forEach((seg: any) => {
    const last = groupedBySpeaker[groupedBySpeaker.length - 1];
    if (last && last.speaker === (seg.speaker_name || seg.speaker_label)) {
      last.segments.push(seg);
    } else {
      groupedBySpeaker.push({
        speaker: seg.speaker_name || seg.speaker_label || 'Unknown',
        segments: [seg],
        startTime: seg.start_time,
      });
    }
  });

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-6 max-w-4xl mx-auto">
      {/* Controls */}
      <div className="flex items-center gap-3 mb-5">
        <div className="relative flex-1">
          <input
            type="text"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search transcript..."
            className="input-base pl-4 text-sm"
          />
        </div>
        <button onClick={onCopy} className="btn-secondary text-xs px-3">
          <Copy className="w-3.5 h-3.5" /> Copy
        </button>
        {isLive && (
          <div className="flex items-center gap-1.5 text-xs text-rose-400 font-medium">
            <div className="live-dot" /> LIVE
          </div>
        )}
      </div>

      {segments.length === 0 ? (
        <div className="card p-10 text-center">
          <Mic className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-400">
            {isLive ? 'Waiting for speech...' : 'No transcript available yet.'}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {groupedBySpeaker.map((group, gi) => {
            const colorClass = speakerColor(gi % 6);
            return (
              <motion.div
                key={`${group.speaker}-${group.startTime}`}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: Math.min(gi * 0.02, 0.3) }}
                className="flex gap-4"
              >
                <div className="flex flex-col items-center flex-shrink-0">
                  <div className={cn('w-8 h-8 rounded-full bg-surface-3 flex items-center justify-center text-xs font-bold', colorClass)}>
                    {group.speaker[0]?.toUpperCase()}
                  </div>
                  {group.segments.length > 1 && (
                    <div className="flex-1 w-px bg-surface-5 mt-1" />
                  )}
                </div>
                <div className="flex-1 pb-2">
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className={cn('text-xs font-semibold', colorClass)}>{group.speaker}</span>
                    <span className="text-[10px] text-slate-600">
                      {formatTimestamp(group.startTime)}
                    </span>
                  </div>
                  <div className="space-y-1">
                    {group.segments.map((seg: any) => (
                      <p
                        key={seg.id}
                        className={cn(
                          'text-sm text-slate-300 leading-relaxed',
                          search && seg.text.toLowerCase().includes(search.toLowerCase()) &&
                          'bg-violet-900/30 rounded px-1'
                        )}
                      >
                        {seg.text}
                      </p>
                    ))}
                  </div>
                </div>
              </motion.div>
            );
          })}
          <div ref={bottomRef} />
        </div>
      )}
    </motion.div>
  );
}

function ActionsTab({ meeting, tasks }: { meeting: any; tasks: any[] }) {
  const [taskStatuses, setTaskStatuses] = useState<Record<string, string>>({});

  const updateTask = async (taskId: string, status: string) => {
    setTaskStatuses((prev) => ({ ...prev, [taskId]: status }));
    try {
      await api.tasks.update(taskId, { status });
      toast.success('Task updated');
    } catch {
      toast.error('Failed to update task');
    }
  };

  const allActionItems = [
    ...tasks.map((t) => ({ ...t, _type: 'task' })),
    ...(meeting.action_items || []).filter((ai: any) =>
      !tasks.some((t) => t.title === ai.title)
    ).map((ai: any) => ({ ...ai, _type: 'ai_item' })),
  ];

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-6 max-w-4xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-300">
          {allActionItems.length} Action Items
        </h3>
        <span className="text-xs text-slate-500">AI-generated from meeting</span>
      </div>

      {allActionItems.length === 0 ? (
        <div className="card p-10 text-center">
          <CheckSquare className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-400">No action items detected yet.</p>
        </div>
      ) : (
        <div className="space-y-2">
          {allActionItems.map((item: any, i: number) => {
            const status = taskStatuses[item.id] || item.status || 'pending';
            return (
              <motion.div
                key={item.id || i}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                className="card p-4 flex items-start gap-4"
              >
                {/* Checkbox */}
                <button
                  onClick={() => item.id && updateTask(item.id, status === 'completed' ? 'pending' : 'completed')}
                  className={cn(
                    'w-5 h-5 rounded-md border-2 flex-shrink-0 mt-0.5 transition-colors flex items-center justify-center',
                    status === 'completed'
                      ? 'bg-emerald-600 border-emerald-600'
                      : 'border-slate-600 hover:border-violet-500'
                  )}
                >
                  {status === 'completed' && (
                    <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </button>

                <div className="flex-1 min-w-0">
                  <p className={cn('text-sm font-medium text-slate-200', status === 'completed' && 'line-through text-slate-500')}>
                    {item.title}
                  </p>
                  <div className="flex items-center gap-3 mt-1.5 flex-wrap">
                    {item.assignee && (
                      <span className="text-xs text-violet-400">→ {item.assignee}</span>
                    )}
                    {item.due_date && (
                      <span className="text-xs text-slate-500">Due: {item.due_date}</span>
                    )}
                    {item.priority && (
                      <span className={cn('badge text-[10px] border', priorityColor(item.priority))}>
                        {item.priority}
                      </span>
                    )}
                    {item.ai_generated && (
                      <span className="badge text-[10px] bg-violet-900/20 text-violet-400 border border-violet-800/30">
                        <Zap className="w-2.5 h-2.5 mr-0.5" /> AI
                      </span>
                    )}
                  </div>
                  {item.context_quote && (
                    <p className="text-xs text-slate-500 mt-1.5 italic border-l-2 border-surface-5 pl-2">
                      "{item.context_quote}"
                    </p>
                  )}
                  {(item.jira_issue_url || item.github_issue_url) && (
                    <div className="flex gap-2 mt-2">
                      {item.jira_issue_url && (
                        <a href={item.jira_issue_url} target="_blank" rel="noreferrer"
                          className="text-xs text-blue-400 flex items-center gap-1 hover:underline">
                          Jira <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                      {item.github_issue_url && (
                        <a href={item.github_issue_url} target="_blank" rel="noreferrer"
                          className="text-xs text-slate-400 flex items-center gap-1 hover:underline">
                          GitHub <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  )}
                </div>
              </motion.div>
            );
          })}
        </div>
      )}
    </motion.div>
  );
}

function InsightsTab({ meeting }: { meeting: any }) {
  const stats = meeting.speaker_stats || {};
  const coaching = meeting.ai_metadata?.coaching_tips || [];

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-6 max-w-4xl mx-auto space-y-5">
      {/* Score cards */}
      <div className="grid grid-cols-3 gap-4">
        {[
          { label: 'Effectiveness', value: meeting.effectiveness_score, desc: 'Meeting productivity' },
          { label: 'Engagement', value: meeting.engagement_score, desc: 'Participation quality' },
          { label: 'Sentiment', value: meeting.sentiment_score, desc: 'Overall tone' },
        ].map(({ label, value, desc }) => (
          <div key={label} className="card p-4 text-center">
            <div className={cn('text-3xl font-bold mb-1', scoreColor(value ?? 0))}>
              {value != null ? `${Math.round(value * 100)}%` : '—'}
            </div>
            <div className="text-sm font-medium text-slate-300">{label}</div>
            <div className="text-xs text-slate-500 mt-0.5">{desc}</div>
          </div>
        ))}
      </div>

      {/* Speaker breakdown */}
      {Object.keys(stats).length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-4 flex items-center gap-2">
            <BarChart2 className="w-3.5 h-3.5" /> Speaker Breakdown
          </h3>
          <div className="space-y-3">
            {Object.entries(stats).map(([name, data]: [string, any], i) => (
              <div key={name}>
                <div className="flex items-center justify-between mb-1">
                  <span className={cn('text-sm font-medium', speakerColor(i))}>
                    {name}
                  </span>
                  <div className="flex items-center gap-3 text-xs text-slate-400">
                    <span>{data.talk_percentage?.toFixed(1)}% talk time</span>
                    <span className="capitalize">{data.engagement_level} engagement</span>
                  </div>
                </div>
                <div className="h-2 bg-surface-4 rounded-full overflow-hidden">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${data.talk_percentage || 0}%` }}
                    transition={{ duration: 0.8, ease: 'easeOut', delay: i * 0.1 }}
                    className="h-full bg-midnight-500 rounded-full"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* AI Coaching tips */}
      {coaching.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-3 flex items-center gap-2">
            <Lightbulb className="w-3.5 h-3.5 text-amber-400" /> AI Coaching Tips
          </h3>
          <div className="space-y-2">
            {coaching.map((tip: string, i: number) => (
              <div key={i} className="flex items-start gap-3 p-3 bg-amber-900/10 border border-amber-800/20 rounded-xl">
                <span className="text-amber-500 text-lg flex-shrink-0 mt-0.5">💡</span>
                <p className="text-sm text-amber-200/80">{tip}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}

function ChatTab({ messages, input, streaming, onInputChange, onSend, chatEndRef }: any) {
  const QUICK_PROMPTS = [
    'Summarize the key decisions',
    'Who is responsible for what?',
    'What were the main blockers?',
    'Draft follow-up email',
    'List all action items',
  ];

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-6 space-y-4 max-w-3xl mx-auto w-full">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center py-8">
            <div className="w-12 h-12 rounded-2xl bg-midnight-600/20 flex items-center justify-center mb-4">
              <MessageSquare className="w-6 h-6 text-violet-500" />
            </div>
            <h3 className="font-semibold text-slate-200 mb-2">Ask anything about this meeting</h3>
            <p className="text-slate-400 text-sm mb-6 text-center max-w-xs">
              Chat with the transcript and AI analysis to get instant answers.
            </p>
            <div className="flex flex-wrap gap-2 justify-center">
              {QUICK_PROMPTS.map((p) => (
                <button
                  key={p}
                  onClick={() => { onInputChange(p); }}
                  className="btn-secondary text-xs px-3 py-2"
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg: any) => (
            <motion.div
              key={msg.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn('flex', msg.role === 'user' ? 'justify-end' : 'justify-start')}
            >
              {msg.role === 'assistant' && (
                <div className="w-7 h-7 rounded-full bg-midnight-600 flex items-center justify-center text-xs flex-shrink-0 mr-3 mt-1">
                  <Zap className="w-3.5 h-3.5 text-white" />
                </div>
              )}
              <div className={cn(
                'max-w-[80%] rounded-2xl px-4 py-3 text-sm',
                msg.role === 'user'
                  ? 'bg-midnight-600 text-white rounded-br-sm'
                  : 'bg-surface-2 border border-[var(--border-subtle)] text-slate-200 rounded-bl-sm'
              )}>
                {msg.role === 'assistant' ? (
                  <div className="markdown-body">
                    <ReactMarkdown>{msg.content || (msg.isStreaming ? '▋' : '')}</ReactMarkdown>
                  </div>
                ) : (
                  msg.content
                )}
              </div>
            </motion.div>
          ))
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Input */}
      <div className="flex-shrink-0 border-t border-[var(--border-subtle)] p-4 max-w-3xl mx-auto w-full">
        <div className="flex gap-3">
          <input
            value={input}
            onChange={(e) => onInputChange(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && onSend()}
            placeholder="Ask about this meeting..."
            className="input-base flex-1"
            disabled={streaming}
          />
          <button
            onClick={onSend}
            disabled={!input.trim() || streaming}
            className="btn-primary px-4 flex-shrink-0"
          >
            {streaming ? <Loader2 className="w-4 h-4 animate-spin" /> : <MessageSquare className="w-4 h-4" />}
          </button>
        </div>
      </div>
    </div>
  );
}
