'use client';

import { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search, Filter, Plus, Video, Clock, Users, ChevronRight,
  Mic, Loader2, RefreshCw, Trash2, MoreVertical, Calendar,
} from 'lucide-react';
import { api } from '@/lib/api';
import { useAuthStore } from '@/store';
import { useOrgSocket } from '@/hooks/useWebSocket';
import {
  cn, formatDuration, relativeTime, statusBadge,
  scoreColor, platformIcon, formatDateTime,
} from '@/lib/utils';
import toast from 'react-hot-toast';

const STATUS_FILTERS = ['all', 'live', 'completed', 'processing', 'scheduled', 'failed'];
const TYPE_FILTERS = ['all', 'standup', 'planning', 'retrospective', 'one_on_one', 'sales', 'general'];

export default function MeetingsPage() {
  const { org } = useAuthStore();
  const [meetings, setMeetings] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const PAGE_SIZE = 20;

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params: any = { page, page_size: PAGE_SIZE };
      if (statusFilter !== 'all') params.status = statusFilter;
      if (searchQuery) params.search = searchQuery;
      const res = await api.meetings.list(params);
      setMeetings(res.data.items);
      setTotal(res.data.total);
    } catch {
      toast.error('Failed to load meetings');
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, searchQuery]);

  useEffect(() => { load(); }, [load]);

  // Debounce search
  useEffect(() => {
    const t = setTimeout(() => setPage(1), 300);
    return () => clearTimeout(t);
  }, [searchQuery]);

  const handleOrgEvent = useCallback((event: any) => {
    if (['meeting_processed', 'meeting_status'].includes(event.type)) {
      load();
    }
  }, [load]);

  useOrgSocket(org?.id || null, handleOrgEvent);

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm('Delete this meeting? This cannot be undone.')) return;
    try {
      await api.meetings.delete(id);
      toast.success('Meeting deleted');
      load();
    } catch {
      toast.error('Failed to delete meeting');
    }
  };

  const handleReprocess = async (id: string, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    try {
      await api.meetings.reprocess(id);
      toast.success('Reprocessing started');
      load();
    } catch {
      toast.error('Failed to reprocess');
    }
  };

  const liveMeetings = meetings.filter((m) => m.status === 'live' || m.status === 'joining');

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-5 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Meetings</h1>
          <p className="text-slate-400 text-sm mt-0.5">{total} total recordings</p>
        </div>
        <Link href="/dashboard/meetings/new">
          <button className="btn-primary">
            <Plus className="w-4 h-4" /> New Meeting
          </button>
        </Link>
      </div>

      {/* Live meetings banner */}
      {liveMeetings.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-rose-900/20 border border-rose-700/40 rounded-2xl p-4 flex items-center gap-4"
        >
          <div className="live-dot flex-shrink-0" />
          <div className="flex-1">
            <span className="font-semibold text-rose-300 text-sm">
              {liveMeetings.length} meeting{liveMeetings.length > 1 ? 's' : ''} in progress
            </span>
            <div className="flex gap-2 mt-1">
              {liveMeetings.map((m) => (
                <Link key={m.id} href={`/dashboard/meetings/${m.id}`}>
                  <span className="text-xs text-rose-300/70 hover:text-rose-300 underline">
                    {m.title || 'Untitled'}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </motion.div>
      )}

      {/* Search + filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search meetings..."
            className="input-base pl-9"
          />
        </div>
        <div className="flex gap-2 overflow-x-auto no-scrollbar">
          {STATUS_FILTERS.map((s) => (
            <button
              key={s}
              onClick={() => { setStatusFilter(s); setPage(1); }}
              className={cn(
                'flex-shrink-0 px-3 py-2 rounded-xl text-xs font-medium transition-all duration-150 capitalize',
                statusFilter === s
                  ? 'bg-midnight-600 text-white'
                  : 'bg-surface-3 text-slate-400 hover:text-slate-200 border border-[var(--border-subtle)]'
              )}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Meetings list */}
      {loading ? (
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="h-24 skeleton rounded-2xl" />
          ))}
        </div>
      ) : meetings.length === 0 ? (
        <EmptyState query={searchQuery} />
      ) : (
        <AnimatePresence mode="popLayout">
          <div className="space-y-2">
            {meetings.map((m, i) => (
              <MeetingCard
                key={m.id}
                meeting={m}
                index={i}
                onDelete={handleDelete}
                onReprocess={handleReprocess}
              />
            ))}
          </div>
        </AnimatePresence>
      )}

      {/* Pagination */}
      {total > PAGE_SIZE && (
        <div className="flex items-center justify-center gap-3 pt-2">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="btn-secondary px-4 py-2 text-xs disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-sm text-slate-400">
            Page {page} of {Math.ceil(total / PAGE_SIZE)}
          </span>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={page * PAGE_SIZE >= total}
            className="btn-secondary px-4 py-2 text-xs disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}

function MeetingCard({ meeting: m, index, onDelete, onReprocess }: any) {
  const { label, className } = statusBadge(m.status);
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.98 }}
      transition={{ delay: index * 0.03 }}
    >
      <Link href={`/dashboard/meetings/${m.id}`}>
        <div className="card-hover p-4 flex items-center gap-4 cursor-pointer group">
          {/* Platform icon / status indicator */}
          <div className="w-12 h-12 rounded-2xl bg-surface-3 flex items-center justify-center text-xl flex-shrink-0 relative">
            {m.status === 'live' ? (
              <div className="absolute inset-0 rounded-2xl bg-rose-900/20 flex items-center justify-center">
                <div className="live-dot" />
              </div>
            ) : (
              <span>{platformIcon(m.platform)}</span>
            )}
          </div>

          {/* Main info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-semibold text-sm text-slate-100 truncate">
                {m.title || 'Untitled Meeting'}
              </span>
              <span className={cn('badge text-[10px] flex-shrink-0', className)}>{label}</span>
              {m.meeting_type && m.meeting_type !== 'general' && (
                <span className="badge text-[10px] flex-shrink-0 bg-surface-4 text-slate-400 border border-surface-5 capitalize">
                  {m.meeting_type.replace(/_/g, ' ')}
                </span>
              )}
            </div>
            <div className="flex items-center gap-3 text-xs text-slate-500">
              {m.started_at && (
                <span className="flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  {formatDateTime(m.started_at)}
                </span>
              )}
              {m.duration_seconds && (
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {formatDuration(m.duration_seconds)}
                </span>
              )}
              {m.participant_count > 0 && (
                <span className="flex items-center gap-1">
                  <Users className="w-3 h-3" />
                  {m.participant_count}
                </span>
              )}
            </div>
            {m.short_summary && (
              <p className="text-xs text-slate-400 mt-1.5 line-clamp-1">{m.short_summary}</p>
            )}
            {m.key_topics && m.key_topics.length > 0 && (
              <div className="flex gap-1.5 mt-1.5 flex-wrap">
                {m.key_topics.slice(0, 4).map((t: string) => (
                  <span key={t} className="text-[10px] px-2 py-0.5 bg-violet-900/20 text-violet-400 rounded-full border border-violet-800/30">
                    {t}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Score */}
          {m.effectiveness_score != null && (
            <div className="flex-shrink-0 text-right">
              <div className={cn('text-lg font-bold', scoreColor(m.effectiveness_score))}>
                {Math.round(m.effectiveness_score * 100)}%
              </div>
              <div className="text-[10px] text-slate-500">effectiveness</div>
            </div>
          )}

          {/* Actions menu */}
          <div className="relative flex-shrink-0" onClick={(e) => e.preventDefault()}>
            <button
              onClick={(e) => { e.preventDefault(); setMenuOpen(!menuOpen); }}
              className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-500 hover:text-slate-200 hover:bg-surface-4 opacity-0 group-hover:opacity-100 transition-opacity"
            >
              <MoreVertical className="w-4 h-4" />
            </button>
            {menuOpen && (
              <div className="absolute right-0 top-9 z-50 bg-surface-2 border border-[var(--border-default)] rounded-xl shadow-xl py-1 w-40"
                onMouseLeave={() => setMenuOpen(false)}
              >
                <button
                  onClick={(e) => onReprocess(m.id, e)}
                  className="flex items-center gap-2 px-3 py-2 text-xs text-slate-300 hover:bg-surface-3 w-full text-left"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Reprocess AI
                </button>
                <button
                  onClick={(e) => onDelete(m.id, e)}
                  className="flex items-center gap-2 px-3 py-2 text-xs text-rose-400 hover:bg-rose-900/20 w-full text-left"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete
                </button>
              </div>
            )}
          </div>

          <ChevronRight className="w-4 h-4 text-slate-600 flex-shrink-0 group-hover:text-slate-400 transition-colors" />
        </div>
      </Link>
    </motion.div>
  );
}

function EmptyState({ query }: { query: string }) {
  return (
    <div className="card p-12 flex flex-col items-center text-center">
      <div className="w-16 h-16 rounded-2xl bg-surface-3 flex items-center justify-center mb-4">
        <Video className="w-8 h-8 text-slate-500" />
      </div>
      <h3 className="font-semibold text-slate-200 mb-2">
        {query ? `No meetings matching "${query}"` : 'No meetings found'}
      </h3>
      <p className="text-slate-400 text-sm mb-5 max-w-xs">
        {query
          ? 'Try a different search term or clear the filters.'
          : 'Add a Google Meet link to get started. MeetMind will join and record automatically.'}
      </p>
      {!query && (
        <Link href="/dashboard/meetings/new">
          <button className="btn-primary">
            <Plus className="w-4 h-4" /> Add Meeting
          </button>
        </Link>
      )}
    </div>
  );
}
