'use client';

import { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  CheckSquare, Plus, Loader2, Filter,
  Clock, Zap, ExternalLink, Trash2,
} from 'lucide-react';
import { api } from '@/lib/api';
import { cn, priorityColor, formatDate, relativeTime } from '@/lib/utils';
import toast from 'react-hot-toast';
import Link from 'next/link';

const STATUS_OPTIONS = ['all', 'pending', 'in_progress', 'completed'];

export default function TasksPage() {
  const [tasks, setTasks] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');
  const [showNew, setShowNew] = useState(false);
  const [newTask, setNewTask] = useState({ title: '', priority: 'medium', due_date: '' });
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    load();
  }, [statusFilter]);

  async function load() {
    setLoading(true);
    try {
      const params = statusFilter !== 'all' ? { status: statusFilter } : {};
      const res = await api.tasks.list(params);
      setTasks(res.data);
    } catch {
      toast.error('Failed to load tasks');
    } finally {
      setLoading(false);
    }
  }

  const updateStatus = async (taskId: string, status: string) => {
    setTasks((prev) =>
      prev.map((t) => (t.id === taskId ? { ...t, status } : t))
    );
    try {
      await api.tasks.update(taskId, { status });
    } catch {
      toast.error('Failed to update task');
    }
  };

  const createTask = async () => {
    if (!newTask.title.trim()) return;
    setCreating(true);
    try {
      const res = await api.tasks.create({
        title: newTask.title,
        priority: newTask.priority,
        due_date: newTask.due_date || undefined,
      });
      setTasks((prev) => [res.data, ...prev]);
      setNewTask({ title: '', priority: 'medium', due_date: '' });
      setShowNew(false);
      toast.success('Task created');
    } catch {
      toast.error('Failed to create task');
    } finally {
      setCreating(false);
    }
  };

  const pending = tasks.filter((t) => t.status === 'pending').length;
  const completed = tasks.filter((t) => t.status === 'completed').length;
  const aiGenerated = tasks.filter((t) => t.ai_generated).length;

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-5 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Action Items</h1>
          <p className="text-slate-400 text-sm mt-0.5">
            {pending} pending · {completed} completed · {aiGenerated} AI-generated
          </p>
        </div>
        <button onClick={() => setShowNew(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> New Task
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: 'Pending', value: pending, color: 'text-amber-400' },
          { label: 'Completed', value: completed, color: 'text-emerald-400' },
          { label: 'AI Generated', value: aiGenerated, color: 'text-violet-400' },
        ].map((s) => (
          <div key={s.label} className="card p-4 text-center">
            <div className={cn('text-2xl font-bold', s.color)}>{s.value}</div>
            <div className="text-xs text-slate-500 mt-0.5">{s.label}</div>
          </div>
        ))}
      </div>

      {/* New task form */}
      <AnimatePresence>
        {showNew && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="card p-5 border-violet-800/40 space-y-4"
          >
            <h3 className="text-sm font-semibold text-slate-200">New Task</h3>
            <input
              autoFocus
              value={newTask.title}
              onChange={(e) => setNewTask({ ...newTask, title: e.target.value })}
              onKeyDown={(e) => e.key === 'Enter' && createTask()}
              placeholder="Task description..."
              className="input-base"
            />
            <div className="flex gap-3">
              <select
                value={newTask.priority}
                onChange={(e) => setNewTask({ ...newTask, priority: e.target.value })}
                className="input-base flex-1"
              >
                <option value="low">Low Priority</option>
                <option value="medium">Medium Priority</option>
                <option value="high">High Priority</option>
              </select>
              <input
                type="date"
                value={newTask.due_date}
                onChange={(e) => setNewTask({ ...newTask, due_date: e.target.value })}
                className="input-base flex-1"
              />
            </div>
            <div className="flex gap-2">
              <button onClick={createTask} disabled={creating} className="btn-primary text-xs px-4">
                {creating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : 'Create Task'}
              </button>
              <button onClick={() => setShowNew(false)} className="btn-ghost text-xs px-4">Cancel</button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Filters */}
      <div className="flex gap-2">
        {STATUS_OPTIONS.map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={cn(
              'px-3 py-1.5 rounded-xl text-xs font-medium transition-all capitalize',
              statusFilter === s
                ? 'bg-midnight-600 text-white'
                : 'bg-surface-3 text-slate-400 hover:text-slate-200 border border-[var(--border-subtle)]'
            )}
          >
            {s.replace(/_/g, ' ')}
          </button>
        ))}
      </div>

      {/* Task list */}
      {loading ? (
        <div className="space-y-2">
          {[...Array(5)].map((_, i) => <div key={i} className="h-16 skeleton rounded-2xl" />)}
        </div>
      ) : tasks.length === 0 ? (
        <div className="card p-10 text-center">
          <CheckSquare className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-400">No tasks here. Record a meeting to auto-generate action items.</p>
        </div>
      ) : (
        <div className="space-y-2">
          <AnimatePresence>
            {tasks.map((task, i) => (
              <motion.div
                key={task.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.98 }}
                transition={{ delay: i * 0.03 }}
                className="card p-4 flex items-start gap-4 group"
              >
                {/* Checkbox */}
                <button
                  onClick={() => updateStatus(task.id, task.status === 'completed' ? 'pending' : 'completed')}
                  className={cn(
                    'w-5 h-5 rounded-md border-2 flex-shrink-0 mt-0.5 transition-all flex items-center justify-center',
                    task.status === 'completed'
                      ? 'bg-emerald-600 border-emerald-600'
                      : 'border-slate-600 hover:border-violet-500'
                  )}
                >
                  {task.status === 'completed' && (
                    <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </button>

                <div className="flex-1 min-w-0">
                  <p className={cn(
                    'text-sm font-medium text-slate-200',
                    task.status === 'completed' && 'line-through text-slate-500'
                  )}>
                    {task.title}
                  </p>
                  <div className="flex items-center gap-3 mt-1.5 flex-wrap">
                    <span className={cn('badge text-[10px] border', priorityColor(task.priority))}>
                      {task.priority}
                    </span>
                    {task.due_date && (
                      <span className="text-xs text-slate-500 flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {formatDate(task.due_date)}
                      </span>
                    )}
                    {task.ai_generated && (
                      <span className="badge text-[10px] bg-violet-900/20 text-violet-400 border border-violet-800/30">
                        <Zap className="w-2.5 h-2.5 mr-0.5" /> AI
                      </span>
                    )}
                    {task.meeting_id && (
                      <Link href={`/dashboard/meetings/${task.meeting_id}`}
                        className="text-[10px] text-violet-400 hover:underline flex items-center gap-1">
                        View meeting <ExternalLink className="w-2.5 h-2.5" />
                      </Link>
                    )}
                  </div>
                  {task.context_quote && (
                    <p className="text-xs text-slate-500 mt-1.5 italic border-l-2 border-surface-5 pl-2 truncate">
                      "{task.context_quote}"
                    </p>
                  )}
                </div>

                {/* Status selector */}
                <select
                  value={task.status}
                  onChange={(e) => updateStatus(task.id, e.target.value)}
                  className="text-xs bg-surface-3 border border-[var(--border-subtle)] rounded-lg px-2 py-1 text-slate-300 opacity-0 group-hover:opacity-100 transition-opacity"
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="completed">Completed</option>
                </select>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
