'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';
import {
  LayoutDashboard, Video, MessageSquare, BarChart3,
  Settings, CreditCard, ChevronLeft, Mic, LogOut,
  Plus, Bell, Zap, Search, Calendar, CheckSquare,
} from 'lucide-react';
import { useAuthStore, useUIStore } from '@/store';
import { cn } from '@/lib/utils';

const NAV_ITEMS = [
  { label: 'Overview', href: '/dashboard', icon: LayoutDashboard, exact: true },
  { label: 'Meetings', href: '/dashboard/meetings', icon: Video },
  { label: 'AI Chat', href: '/dashboard/chat', icon: MessageSquare },
  { label: 'Tasks', href: '/dashboard/tasks', icon: CheckSquare },
  { label: 'Analytics', href: '/dashboard/analytics', icon: BarChart3 },
  { label: 'Schedule', href: '/dashboard/schedule', icon: Calendar },
];

const BOTTOM_ITEMS = [
  { label: 'Settings', href: '/dashboard/settings', icon: Settings },
  { label: 'Billing', href: '/dashboard/billing', icon: CreditCard },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user, org, logout } = useAuthStore();
  const { sidebarOpen, toggleSidebar } = useUIStore();

  const isActive = (href: string, exact?: boolean) =>
    exact ? pathname === href : pathname.startsWith(href);

  const tierColors = {
    free: 'text-slate-400 bg-slate-800',
    pro: 'text-violet-300 bg-violet-900/40',
    enterprise: 'text-amber-300 bg-amber-900/30',
  };

  return (
    <motion.aside
      animate={{ width: sidebarOpen ? 240 : 64 }}
      transition={{ duration: 0.2, ease: 'easeInOut' }}
      className="relative flex-shrink-0 h-screen bg-surface-1 border-r border-[var(--border-subtle)] flex flex-col overflow-hidden z-20"
    >
      {/* Logo */}
      <div className="h-16 flex items-center px-4 border-b border-[var(--border-subtle)] gap-3 flex-shrink-0">
        <div className="w-8 h-8 rounded-xl bg-midnight-600 flex items-center justify-center shadow-glow-sm flex-shrink-0">
          <Mic className="w-4 h-4 text-white" />
        </div>
        <AnimatePresence>
          {sidebarOpen && (
            <motion.span
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -8 }}
              className="font-bold text-slate-100 text-lg tracking-tight whitespace-nowrap"
            >
              MeetMind
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      {/* New Meeting CTA */}
      <div className="p-3 flex-shrink-0">
        <Link href="/dashboard/meetings/new">
          <motion.button
            whileTap={{ scale: 0.97 }}
            className={cn(
              'w-full flex items-center gap-2.5 rounded-xl py-2.5 font-medium text-sm',
              'bg-midnight-600 hover:bg-midnight-500 text-white transition-colors duration-150',
              'shadow-glow-sm',
              sidebarOpen ? 'px-3' : 'justify-center px-2'
            )}
          >
            <Plus className="w-4 h-4 flex-shrink-0" />
            {sidebarOpen && <span>New Meeting</span>}
          </motion.button>
        </Link>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-2 py-2 space-y-0.5 overflow-y-auto no-scrollbar">
        {NAV_ITEMS.map((item) => {
          const active = isActive(item.href, item.exact);
          return (
            <Link key={item.href} href={item.href}>
              <motion.div
                whileTap={{ scale: 0.98 }}
                className={cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 cursor-pointer',
                  active
                    ? 'bg-midnight-600/30 text-violet-300 border border-midnight-600/40'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-surface-3',
                  !sidebarOpen && 'justify-center'
                )}
              >
                <item.icon
                  className={cn('w-4 h-4 flex-shrink-0', active && 'text-violet-400')}
                />
                {sidebarOpen && (
                  <span className="whitespace-nowrap">{item.label}</span>
                )}
                {active && sidebarOpen && (
                  <motion.div
                    layoutId="active-indicator"
                    className="ml-auto w-1.5 h-1.5 rounded-full bg-violet-400"
                  />
                )}
              </motion.div>
            </Link>
          );
        })}
      </nav>

      {/* Bottom section */}
      <div className="border-t border-[var(--border-subtle)] px-2 py-2 space-y-0.5 flex-shrink-0">
        {BOTTOM_ITEMS.map((item) => (
          <Link key={item.href} href={item.href}>
            <div
              className={cn(
                'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 cursor-pointer text-slate-400 hover:text-slate-200 hover:bg-surface-3',
                !sidebarOpen && 'justify-center'
              )}
            >
              <item.icon className="w-4 h-4 flex-shrink-0" />
              {sidebarOpen && <span>{item.label}</span>}
            </div>
          </Link>
        ))}

        {/* User */}
        <div
          className={cn(
            'flex items-center gap-3 px-3 py-2.5 mt-1 rounded-xl cursor-pointer',
            'hover:bg-surface-3 transition-colors',
            !sidebarOpen && 'justify-center'
          )}
        >
          <div className="w-7 h-7 rounded-full bg-midnight-600 flex items-center justify-center text-xs font-bold text-white flex-shrink-0">
            {user?.full_name?.[0] || user?.email?.[0] || 'U'}
          </div>
          {sidebarOpen && (
            <div className="flex-1 min-w-0">
              <div className="text-xs font-medium text-slate-200 truncate">
                {user?.full_name || user?.email}
              </div>
              <div className={cn('text-[10px] font-medium px-1.5 py-0.5 rounded-full inline-block mt-0.5', tierColors[org?.subscription_tier || 'free'])}>
                {(org?.subscription_tier || 'free').toUpperCase()}
              </div>
            </div>
          )}
          {sidebarOpen && (
            <button onClick={logout} className="text-slate-500 hover:text-slate-300">
              <LogOut className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Collapse toggle */}
      <button
        onClick={toggleSidebar}
        className="absolute top-[72px] -right-3 w-6 h-6 rounded-full bg-surface-3 border border-[var(--border-subtle)] flex items-center justify-center text-slate-400 hover:text-slate-200 transition-colors z-10"
      >
        <motion.div animate={{ rotate: sidebarOpen ? 0 : 180 }}>
          <ChevronLeft className="w-3.5 h-3.5" />
        </motion.div>
      </button>
    </motion.aside>
  );
}
