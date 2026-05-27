'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { motion } from 'framer-motion';
import { ArrowLeft, Video, Calendar, Link as LinkIcon, Loader2, Zap, Clock } from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '@/lib/api';

export default function NewMeetingPage() {
  const router = useRouter();
  const [url, setUrl] = useState('');
  const [title, setTitle] = useState('');
  const [scheduleMode, setScheduleMode] = useState(false);
  const [scheduledAt, setScheduledAt] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    setLoading(true);
    try {
      const payload: any = { meeting_url: url, title: title || undefined };
      if (scheduleMode && scheduledAt) {
        payload.scheduled_at = new Date(scheduledAt).toISOString();
      }
      const res = await api.meetings.create(payload);
      toast.success(scheduleMode ? 'Meeting scheduled!' : 'Bot is joining your meeting…');
      router.push(`/dashboard/meetings/${res.data.id}`);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to create meeting');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 max-w-xl mx-auto animate-fade-in">
      <button onClick={() => router.back()} className="btn-ghost mb-6">
        <ArrowLeft className="w-4 h-4" /> Back
      </button>

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-100 mb-1">Add a Meeting</h1>
        <p className="text-slate-400 text-sm">
          Paste your Google Meet link and MeetMind will join, transcribe, and analyze it.
        </p>
      </div>

      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="card p-6">
        <form onSubmit={handleSubmit} className="space-y-5">
          {/* Meeting URL */}
          <div>
            <label className="text-xs font-medium text-slate-400 mb-2 block">Meeting URL *</label>
            <div className="relative">
              <LinkIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://meet.google.com/xxx-xxxx-xxx"
                className="input-base pl-9"
                required
              />
            </div>
            <p className="text-[11px] text-slate-500 mt-1.5">
              Supports Google Meet · Zoom · Microsoft Teams
            </p>
          </div>

          {/* Title (optional) */}
          <div>
            <label className="text-xs font-medium text-slate-400 mb-2 block">
              Title <span className="text-slate-600">(optional)</span>
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Weekly Product Standup"
              className="input-base"
            />
          </div>

          {/* Schedule toggle */}
          <div className="flex items-center gap-3 py-1">
            <button
              type="button"
              onClick={() => setScheduleMode(!scheduleMode)}
              className={`w-10 h-5 rounded-full transition-colors flex items-center ${
                scheduleMode ? 'bg-midnight-500' : 'bg-surface-4'
              }`}
            >
              <div className={`w-4 h-4 rounded-full bg-white transition-transform mx-0.5 ${
                scheduleMode ? 'translate-x-5' : 'translate-x-0'
              }`} />
            </button>
            <span className="text-sm text-slate-300">Schedule for later</span>
          </div>

          {/* Scheduled time */}
          {scheduleMode && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
            >
              <label className="text-xs font-medium text-slate-400 mb-2 block">
                <Clock className="w-3.5 h-3.5 inline mr-1" /> Schedule Time
              </label>
              <input
                type="datetime-local"
                value={scheduledAt}
                onChange={(e) => setScheduledAt(e.target.value)}
                className="input-base"
                required={scheduleMode}
                min={new Date().toISOString().slice(0, 16)}
              />
            </motion.div>
          )}

          {/* Info box */}
          <div className="bg-violet-900/15 border border-violet-800/30 rounded-xl p-4">
            <div className="flex items-start gap-3">
              <Zap className="w-4 h-4 text-violet-400 flex-shrink-0 mt-0.5" />
              <div className="text-xs text-slate-400 space-y-1">
                <p><span className="text-slate-300 font-medium">What happens next:</span></p>
                <p>1. MeetMind bot joins the meeting with camera & mic off</p>
                <p>2. Audio is captured and transcribed in real-time</p>
                <p>3. After the call, AI generates summary, action items & insights</p>
                <p>4. You get notified when analysis is ready</p>
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading || !url.trim()}
            className="btn-primary w-full justify-center py-3"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : scheduleMode ? (
              <><Calendar className="w-4 h-4" /> Schedule Meeting</>
            ) : (
              <><Video className="w-4 h-4" /> Join Now</>
            )}
          </button>
        </form>
      </motion.div>
    </div>
  );
}
