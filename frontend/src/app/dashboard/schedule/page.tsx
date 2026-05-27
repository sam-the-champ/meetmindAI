'use client';

import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Calendar, Plus, Clock, Link as LinkIcon, Loader2, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { cn, formatDateTime } from '@/lib/utils';
import toast from 'react-hot-toast';

export default function SchedulePage() {
  const [schedules, setSchedules] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ meeting_url: '', scheduled_at: '', title: '' });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.meetings.scheduleList()
      .then((r) => setSchedules(r.data))
      .catch(() => toast.error('Failed to load schedules'))
      .finally(() => setLoading(false));
  }, []);

  const createSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.meetings.schedule({
        meeting_url: form.meeting_url,
        scheduled_at: new Date(form.scheduled_at).toISOString(),
        title: form.title || undefined,
      });
      setSchedules([...schedules, res.data]);
      setForm({ meeting_url: '', scheduled_at: '', title: '' });
      setShowForm(false);
      toast.success('Meeting scheduled!');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to schedule');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-5 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Scheduled Meetings</h1>
          <p className="text-slate-400 text-sm mt-0.5">
            Bot will auto-join at the scheduled time
          </p>
        </div>
        <button onClick={() => setShowForm(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> Schedule Meeting
        </button>
      </div>

      {showForm && (
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          className="card p-6 border-violet-800/40"
        >
          <h3 className="text-sm font-semibold text-slate-200 mb-4">New Scheduled Meeting</h3>
          <form onSubmit={createSchedule} className="space-y-4">
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Meeting URL *</label>
              <div className="relative">
                <LinkIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  value={form.meeting_url}
                  onChange={(e) => setForm({ ...form, meeting_url: e.target.value })}
                  placeholder="https://meet.google.com/xxx-xxxx-xxx"
                  className="input-base pl-9"
                  required
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Schedule Time *</label>
              <div className="relative">
                <Clock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  type="datetime-local"
                  value={form.scheduled_at}
                  onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })}
                  className="input-base pl-9"
                  min={new Date().toISOString().slice(0, 16)}
                  required
                />
              </div>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Title (optional)</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Weekly Sprint Review"
                className="input-base"
              />
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={saving} className="btn-primary text-xs px-4">
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : 'Schedule Bot'}
              </button>
              <button type="button" onClick={() => setShowForm(false)} className="btn-ghost text-xs px-4">
                Cancel
              </button>
            </div>
          </form>
        </motion.div>
      )}

      {loading ? (
        <div className="space-y-2">
          {[...Array(3)].map((_, i) => <div key={i} className="h-20 skeleton rounded-2xl" />)}
        </div>
      ) : schedules.length === 0 ? (
        <div className="card p-10 text-center">
          <Calendar className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-400 text-sm">No scheduled meetings. Click "Schedule Meeting" to add one.</p>
        </div>
      ) : (
        <div className="space-y-2">
          {schedules.map((s, i) => (
            <motion.div
              key={s.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
              className="card p-4 flex items-center gap-4"
            >
              <div className="w-10 h-10 rounded-xl bg-violet-900/20 flex items-center justify-center flex-shrink-0">
                <Calendar className="w-5 h-5 text-violet-400" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-slate-200 truncate">
                  {s.title || 'Untitled Meeting'}
                </p>
                <p className="text-xs text-slate-500 mt-0.5 flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {formatDateTime(s.scheduled_at)}
                </p>
                <p className="text-[10px] text-slate-600 mt-0.5 truncate">{s.meeting_url}</p>
              </div>
              <span className={cn(
                'badge text-[10px]',
                s.status === 'scheduled' ? 'bg-violet-900/20 text-violet-400 border border-violet-800/30' :
                s.status === 'launched' ? 'bg-emerald-900/20 text-emerald-400 border border-emerald-800/30' :
                'bg-surface-4 text-slate-400'
              )}>
                {s.status}
              </span>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}
