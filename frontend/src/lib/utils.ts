import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { formatDistanceToNow, format } from 'date-fns';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDuration(seconds: number): string {
  if (!seconds) return '0m';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

export function relativeTime(dateStr: string): string {
  try {
    return formatDistanceToNow(new Date(dateStr), { addSuffix: true });
  } catch {
    return dateStr;
  }
}

export function formatDate(dateStr: string, fmt = 'MMM d, yyyy'): string {
  try {
    return format(new Date(dateStr), fmt);
  } catch {
    return dateStr;
  }
}

export function formatDateTime(dateStr: string): string {
  try {
    return format(new Date(dateStr), 'MMM d, yyyy · h:mm a');
  } catch {
    return dateStr;
  }
}

export function scoreColor(score: number): string {
  if (score >= 0.75) return 'text-emerald-400';
  if (score >= 0.5) return 'text-amber-400';
  return 'text-rose-400';
}

export function scoreBg(score: number): string {
  if (score >= 0.75) return 'bg-emerald-900/30 text-emerald-400';
  if (score >= 0.5) return 'bg-amber-900/30 text-amber-400';
  return 'bg-rose-900/30 text-rose-400';
}

export function statusBadge(status: string): { label: string; className: string } {
  const map: Record<string, { label: string; className: string }> = {
    live: { label: 'LIVE', className: 'bg-rose-900/40 text-rose-300 border border-rose-700/40' },
    joining: { label: 'Joining', className: 'bg-amber-900/30 text-amber-300 border border-amber-700/30' },
    processing: { label: 'Processing', className: 'bg-blue-900/30 text-blue-300 border border-blue-700/30' },
    completed: { label: 'Completed', className: 'bg-emerald-900/20 text-emerald-400 border border-emerald-700/30' },
    failed: { label: 'Failed', className: 'bg-rose-900/20 text-rose-400 border border-rose-700/30' },
    scheduled: { label: 'Scheduled', className: 'bg-surface-4 text-slate-400 border border-surface-5' },
  };
  return map[status] || { label: status, className: 'bg-surface-4 text-slate-400' };
}

export function platformIcon(platform: string): string {
  const icons: Record<string, string> = {
    google_meet: '🎥',
    zoom: '💻',
    teams: '🔷',
    discord: '🎮',
    slack_huddle: '💬',
  };
  return icons[platform] || '📹';
}

export function priorityColor(priority: string): string {
  const map: Record<string, string> = {
    high: 'text-rose-400 bg-rose-900/20 border-rose-700/30',
    medium: 'text-amber-400 bg-amber-900/20 border-amber-700/30',
    low: 'text-emerald-400 bg-emerald-900/20 border-emerald-700/30',
  };
  return map[priority] || 'text-slate-400 bg-surface-3';
}

export function speakerColor(index: number): string {
  const colors = [
    'text-violet-400', 'text-cyan-400', 'text-emerald-400',
    'text-amber-400', 'text-rose-400', 'text-blue-400',
  ];
  return colors[index % colors.length];
}

export function truncate(text: string, max: number): string {
  if (!text) return '';
  return text.length > max ? `${text.slice(0, max)}...` : text;
}

export function formatTimestamp(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}
