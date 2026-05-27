'use client';

import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from 'recharts';
import { TrendingUp, Clock, AlertTriangle, BarChart2, Loader2 } from 'lucide-react';
import { api } from '@/lib/api';
import { cn, scoreColor } from '@/lib/utils';
import toast from 'react-hot-toast';

const COLORS = ['#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#f43f5e', '#3b82f6'];

const CUSTOM_TOOLTIP_STYLE = {
  backgroundColor: '#12122e',
  border: '1px solid rgba(139,92,246,0.2)',
  borderRadius: '12px',
  color: '#e2e8f0',
  fontSize: '12px',
};

export default function AnalyticsPage() {
  const [overview, setOverview] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [recurringIssues, setRecurringIssues] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [dayRange, setDayRange] = useState(30);
  const [reportLoading, setReportLoading] = useState(false);
  const [report, setReport] = useState('');

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const [ovRes, tlRes, riRes] = await Promise.all([
          api.analytics.overview(dayRange),
          api.analytics.timeline(dayRange),
          api.analytics.recurringIssues(),
        ]);
        setOverview(ovRes.data);
        setTimeline(tlRes.data);
        setRecurringIssues(riRes.data);
      } catch {
        toast.error('Failed to load analytics');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [dayRange]);

  const generateReport = async () => {
    setReportLoading(true);
    try {
      const res = await api.analytics.report({ report_type: 'weekly', days: 7 });
      setReport(res.data.report);
    } catch {
      toast.error('Report generation failed');
    } finally {
      setReportLoading(false);
    }
  };

  const typeData = Object.entries(overview?.meeting_type_breakdown || {}).map(([name, value]) => ({
    name: name.replace(/_/g, ' '),
    value,
  }));

  if (loading) {
    return (
      <div className="p-6 flex items-center justify-center min-h-64">
        <Loader2 className="w-8 h-8 text-violet-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Analytics</h1>
          <p className="text-slate-400 text-sm mt-0.5">Meeting intelligence & team productivity</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex gap-1 bg-surface-3 rounded-xl p-1">
            {[7, 30, 90].map((d) => (
              <button
                key={d}
                onClick={() => setDayRange(d)}
                className={cn(
                  'px-3 py-1.5 rounded-lg text-xs font-medium transition-all',
                  dayRange === d ? 'bg-midnight-600 text-white' : 'text-slate-400 hover:text-slate-200'
                )}
              >
                {d}d
              </button>
            ))}
          </div>
          <button
            onClick={generateReport}
            disabled={reportLoading}
            className="btn-secondary text-xs"
          >
            {reportLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <BarChart2 className="w-3.5 h-3.5" />}
            Generate Report
          </button>
        </div>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Meetings', value: overview?.total_meetings ?? 0, sub: `${overview?.meetings_this_week ?? 0} this week`, color: 'text-violet-400' },
          { label: 'Minutes Recorded', value: `${overview?.total_minutes ?? 0}m`, sub: `${Math.round((overview?.minutes_used ?? 0))} used`, color: 'text-cyan-400' },
          { label: 'Avg Effectiveness', value: `${Math.round((overview?.avg_effectiveness ?? 0) * 100)}%`, sub: 'meeting quality', color: overview ? scoreColor(overview.avg_effectiveness) : 'text-slate-400' },
          { label: 'Action Items', value: overview?.total_action_items ?? 0, sub: 'AI-generated', color: 'text-amber-400' },
        ].map((k) => (
          <div key={k.label} className="card p-5">
            <div className={cn('text-3xl font-bold mb-1', k.color)}>{k.value}</div>
            <div className="text-sm text-slate-300 font-medium">{k.label}</div>
            <div className="text-xs text-slate-500 mt-0.5">{k.sub}</div>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid lg:grid-cols-3 gap-5">
        {/* Timeline */}
        <div className="lg:col-span-2 card p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Meetings Over Time</h3>
          {timeline.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: '#64748b', fontSize: 11 }}
                  tickFormatter={(v) => v.slice(5)}
                />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} />
                <Tooltip contentStyle={CUSTOM_TOOLTIP_STYLE} />
                <Bar dataKey="meetings" fill="#8b5cf6" radius={[4, 4, 0, 0]} name="Meetings" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-slate-500 text-sm">
              Not enough data yet
            </div>
          )}
        </div>

        {/* Meeting types pie */}
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Meeting Types</h3>
          {typeData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={typeData} cx="50%" cy="50%" innerRadius={55} outerRadius={80}
                  paddingAngle={3} dataKey="value">
                  {typeData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={CUSTOM_TOOLTIP_STYLE} />
                <Legend
                  formatter={(v) => <span style={{ color: '#94a3b8', fontSize: 11 }}>{v}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-slate-500 text-sm">
              No data
            </div>
          )}
        </div>
      </div>

      {/* Effectiveness trend */}
      {timeline.length > 0 && (
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-emerald-400" /> Effectiveness Trend
          </h3>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={timeline}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
              <YAxis domain={[0, 1]} tick={{ fill: '#64748b', fontSize: 11 }} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
              <Tooltip
                contentStyle={CUSTOM_TOOLTIP_STYLE}
                formatter={(v: any) => [`${Math.round(v * 100)}%`, 'Effectiveness']}
              />
              <Line
                type="monotone" dataKey="effectiveness" stroke="#10b981"
                strokeWidth={2} dot={{ fill: '#10b981', r: 3 }}
                activeDot={{ r: 5, fill: '#10b981' }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Recurring issues */}
      {recurringIssues?.recurring_issues?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" /> Recurring Issues
          </h3>
          <div className="space-y-3">
            {recurringIssues.recurring_issues.map((issue: any, i: number) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.06 }}
                className="flex items-start gap-4 p-4 bg-amber-900/10 border border-amber-800/20 rounded-xl"
              >
                <div className={cn(
                  'badge flex-shrink-0 mt-0.5',
                  issue.severity === 'high' ? 'bg-rose-900/30 text-rose-400 border-rose-700/30' :
                  issue.severity === 'medium' ? 'bg-amber-900/30 text-amber-400 border-amber-700/30' :
                  'bg-surface-4 text-slate-400'
                )}>
                  {issue.severity}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-200">{issue.issue}</p>
                  <p className="text-xs text-slate-500 mt-1">{issue.frequency}</p>
                  {issue.recommendation && (
                    <p className="text-xs text-violet-300 mt-1.5 flex items-start gap-1">
                      💡 {issue.recommendation}
                    </p>
                  )}
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {/* Top topics */}
      {overview?.top_topics?.length > 0 && (
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Trending Topics ({dayRange}d)</h3>
          <div className="flex flex-wrap gap-2">
            {overview.top_topics.map((topic: string, i: number) => (
              <span
                key={topic}
                className="badge bg-violet-900/20 text-violet-300 border border-violet-800/30"
                style={{ fontSize: `${Math.max(10, 14 - i)}px` }}
              >
                {topic}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Generated report */}
      {report && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="card p-6"
        >
          <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
            <BarChart2 className="w-4 h-4 text-violet-400" /> AI-Generated Report
          </h3>
          <div className="markdown-body text-sm prose max-w-none">
            <pre className="whitespace-pre-wrap text-slate-300 text-sm leading-relaxed font-sans">{report}</pre>
          </div>
        </motion.div>
      )}
    </div>
  );
}
