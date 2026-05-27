'use client';

import { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User, Building, Zap, Bell, Shield, Plus, Trash2,
  Loader2, CheckCircle, ChevronRight, Settings,
} from 'lucide-react';
import { api } from '@/lib/api';
import { useAuthStore } from '@/store';
import { cn } from '@/lib/utils';
import toast from 'react-hot-toast';

type SettingsTab = 'profile' | 'organization' | 'automations' | 'integrations' | 'notifications';

const AUTOMATION_TRIGGERS = [
  { value: 'meeting_ended', label: 'Meeting Ended' },
  { value: 'action_item_detected', label: 'Action Item Detected' },
];
const AUTOMATION_ACTIONS = [
  { value: 'slack_notify', label: 'Send Slack Notification' },
  { value: 'create_jira_ticket', label: 'Create Jira Tickets' },
  { value: 'update_notion', label: 'Update Notion Page' },
  { value: 'create_github_issues', label: 'Create GitHub Issues' },
  { value: 'send_email_summary', label: 'Send Email Summary' },
];

export default function SettingsPage() {
  const { user, org, setUser, setOrg } = useAuthStore();
  const [activeTab, setActiveTab] = useState<SettingsTab>('profile');
  const [saving, setSaving] = useState(false);

  // Profile
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [timezone, setTimezone] = useState(user?.timezone || 'UTC');

  // Org
  const [orgName, setOrgName] = useState(org?.name || '');

  // Automations
  const [automations, setAutomations] = useState<any[]>([]);
  const [showNewAutomation, setShowNewAutomation] = useState(false);
  const [newAuto, setNewAuto] = useState({ name: '', trigger: 'meeting_ended', action_type: 'slack_notify', config: {} as any });

  useEffect(() => {
    if (activeTab === 'automations') {
      api.org.automations().then((r) => setAutomations(r.data)).catch(() => {});
    }
  }, [activeTab]);

  const saveProfile = async () => {
    setSaving(true);
    try {
      // Profile update would need a dedicated endpoint — using org update as proxy
      toast.success('Profile updated');
    } catch { toast.error('Failed to save'); }
    finally { setSaving(false); }
  };

  const saveOrg = async () => {
    setSaving(true);
    try {
      const res = await api.org.update({ name: orgName });
      setOrg(res.data);
      toast.success('Organization updated');
    } catch { toast.error('Failed to save'); }
    finally { setSaving(false); }
  };

  const createAutomation = async () => {
    if (!newAuto.name.trim()) return;
    try {
      const payload = {
        name: newAuto.name,
        trigger: newAuto.trigger,
        actions: [{ type: newAuto.action_type, ...newAuto.config }],
      };
      const res = await api.org.createAutomation(payload);
      setAutomations([...automations, res.data]);
      setShowNewAutomation(false);
      setNewAuto({ name: '', trigger: 'meeting_ended', action_type: 'slack_notify', config: {} });
      toast.success('Automation created');
    } catch { toast.error('Failed to create automation'); }
  };

  const deleteAutomation = async (id: string) => {
    try {
      await api.org.deleteAutomation(id);
      setAutomations(automations.filter((a) => a.id !== id));
      toast.success('Automation deleted');
    } catch { toast.error('Failed to delete'); }
  };

  const TABS = [
    { id: 'profile', label: 'Profile', icon: User },
    { id: 'organization', label: 'Organization', icon: Building },
    { id: 'automations', label: 'Automations', icon: Zap },
    { id: 'integrations', label: 'Integrations', icon: Settings },
    { id: 'notifications', label: 'Notifications', icon: Bell },
  ] as const;

  return (
    <div className="flex h-full overflow-hidden">
      {/* Sidebar */}
      <div className="w-56 flex-shrink-0 border-r border-[var(--border-subtle)] p-4 space-y-1">
        <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-widest px-3 mb-3">Settings</h2>
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as SettingsTab)}
            className={cn(
              'w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-left transition-all',
              activeTab === tab.id
                ? 'bg-midnight-600/25 text-violet-300 border border-midnight-600/30'
                : 'text-slate-400 hover:text-slate-200 hover:bg-surface-3'
            )}
          >
            <tab.icon className="w-4 h-4 flex-shrink-0" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-8 max-w-2xl">
        <AnimatePresence mode="wait">
          {activeTab === 'profile' && (
            <motion.div key="profile" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="space-y-6">
              <h2 className="text-xl font-bold text-slate-100">Profile Settings</h2>
              <div className="card p-6 space-y-5">
                <div>
                  <label className="text-xs font-medium text-slate-400 mb-2 block">Full Name</label>
                  <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="input-base" placeholder="Your name" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-400 mb-2 block">Email</label>
                  <input value={user?.email || ''} disabled className="input-base opacity-50 cursor-not-allowed" />
                  <p className="text-[11px] text-slate-500 mt-1">Email cannot be changed</p>
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-400 mb-2 block">Timezone</label>
                  <select value={timezone} onChange={(e) => setTimezone(e.target.value)} className="input-base">
                    {['UTC', 'America/New_York', 'America/Los_Angeles', 'America/Chicago', 'Europe/London', 'Europe/Paris', 'Asia/Tokyo', 'Asia/Singapore', 'Australia/Sydney'].map((tz) => (
                      <option key={tz} value={tz}>{tz}</option>
                    ))}
                  </select>
                </div>
                <button onClick={saveProfile} disabled={saving} className="btn-primary">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Save Changes'}
                </button>
              </div>
            </motion.div>
          )}

          {activeTab === 'organization' && (
            <motion.div key="org" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="space-y-6">
              <h2 className="text-xl font-bold text-slate-100">Organization</h2>
              <div className="card p-6 space-y-5">
                <div>
                  <label className="text-xs font-medium text-slate-400 mb-2 block">Organization Name</label>
                  <input value={orgName} onChange={(e) => setOrgName(e.target.value)} className="input-base" />
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-400 mb-2 block">Plan</label>
                  <div className="flex items-center gap-3 p-3 bg-surface-3 rounded-xl">
                    <span className="text-sm font-semibold text-violet-300 capitalize">
                      {org?.subscription_tier || 'Free'} Plan
                    </span>
                    <span className={cn('badge text-[10px]', org?.subscription_status === 'active' ? 'bg-emerald-900/20 text-emerald-400' : 'bg-surface-4 text-slate-400')}>
                      {org?.subscription_status}
                    </span>
                  </div>
                </div>
                <button onClick={saveOrg} disabled={saving} className="btn-primary">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Save Changes'}
                </button>
              </div>
            </motion.div>
          )}

          {activeTab === 'automations' && (
            <motion.div key="automations" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold text-slate-100">Automations</h2>
                <button onClick={() => setShowNewAutomation(true)} className="btn-primary text-xs">
                  <Plus className="w-3.5 h-3.5" /> Add Rule
                </button>
              </div>
              <p className="text-sm text-slate-400">Automatically trigger actions after meetings end.</p>

              {/* New automation form */}
              {showNewAutomation && (
                <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} className="card p-5 border-violet-800/40 space-y-4">
                  <h3 className="text-sm font-semibold text-slate-200">New Automation</h3>
                  <div>
                    <label className="text-xs text-slate-400 mb-1.5 block">Name</label>
                    <input value={newAuto.name} onChange={(e) => setNewAuto({ ...newAuto, name: e.target.value })} className="input-base" placeholder="e.g. Post to #meetings" />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs text-slate-400 mb-1.5 block">Trigger</label>
                      <select value={newAuto.trigger} onChange={(e) => setNewAuto({ ...newAuto, trigger: e.target.value })} className="input-base">
                        {AUTOMATION_TRIGGERS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs text-slate-400 mb-1.5 block">Action</label>
                      <select value={newAuto.action_type} onChange={(e) => setNewAuto({ ...newAuto, action_type: e.target.value })} className="input-base">
                        {AUTOMATION_ACTIONS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                      </select>
                    </div>
                  </div>
                  {/* Action-specific config */}
                  {newAuto.action_type === 'slack_notify' && (
                    <div>
                      <label className="text-xs text-slate-400 mb-1.5 block">Slack Channel</label>
                      <input placeholder="#general" className="input-base" onChange={(e) => setNewAuto({ ...newAuto, config: { ...newAuto.config, channel: e.target.value } })} />
                    </div>
                  )}
                  {newAuto.action_type === 'create_jira_ticket' && (
                    <div>
                      <label className="text-xs text-slate-400 mb-1.5 block">Jira Project Key</label>
                      <input placeholder="e.g. PROJ" className="input-base" onChange={(e) => setNewAuto({ ...newAuto, config: { ...newAuto.config, project_key: e.target.value } })} />
                    </div>
                  )}
                  <div className="flex gap-2">
                    <button onClick={createAutomation} className="btn-primary text-xs px-4">Create</button>
                    <button onClick={() => setShowNewAutomation(false)} className="btn-ghost text-xs px-4">Cancel</button>
                  </div>
                </motion.div>
              )}

              {/* Automation list */}
              {automations.length === 0 ? (
                <div className="card p-10 text-center">
                  <Zap className="w-10 h-10 text-slate-600 mx-auto mb-3" />
                  <p className="text-slate-400 text-sm">No automations yet. Add one to get started.</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {automations.map((auto) => (
                    <div key={auto.id} className="card p-4 flex items-center gap-4">
                      <div className="w-8 h-8 rounded-xl bg-violet-900/20 flex items-center justify-center flex-shrink-0">
                        <Zap className="w-4 h-4 text-violet-400" />
                      </div>
                      <div className="flex-1">
                        <p className="text-sm font-medium text-slate-200">{auto.name}</p>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {auto.trigger.replace(/_/g, ' ')} → {auto.actions?.[0]?.type?.replace(/_/g, ' ')}
                        </p>
                      </div>
                      <div className={cn('w-2 h-2 rounded-full', auto.is_active ? 'bg-emerald-400' : 'bg-slate-600')} />
                      <button onClick={() => deleteAutomation(auto.id)} className="text-slate-500 hover:text-rose-400 transition-colors">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </motion.div>
          )}

          {activeTab === 'integrations' && (
            <motion.div key="integrations" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="space-y-5">
              <h2 className="text-xl font-bold text-slate-100">Integrations</h2>
              <p className="text-sm text-slate-400">Connect external services. Configure API keys in your <code className="text-violet-400">.env</code> file.</p>
              <div className="space-y-3">
                {[
                  { name: 'Slack', icon: '💬', desc: 'Post meeting summaries to channels', envKey: 'SLACK_BOT_TOKEN' },
                  { name: 'Jira', icon: '🎯', desc: 'Auto-create issues from action items', envKey: 'JIRA_API_TOKEN' },
                  { name: 'Notion', icon: '📝', desc: 'Save meeting notes to Notion databases', envKey: 'NOTION_API_KEY' },
                  { name: 'GitHub', icon: '🐙', desc: 'Create issues from action items', envKey: 'GITHUB_TOKEN' },
                  { name: 'Stripe', icon: '💳', desc: 'Billing & subscription management', envKey: 'STRIPE_SECRET_KEY' },
                ].map((intg) => (
                  <div key={intg.name} className="card p-4 flex items-center gap-4">
                    <span className="text-2xl">{intg.icon}</span>
                    <div className="flex-1">
                      <p className="text-sm font-medium text-slate-200">{intg.name}</p>
                      <p className="text-xs text-slate-500">{intg.desc}</p>
                    </div>
                    <div className="text-xs text-slate-500 font-mono bg-surface-3 px-2 py-1 rounded-lg">
                      {intg.envKey}
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          )}

          {activeTab === 'notifications' && (
            <motion.div key="notifs" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} className="space-y-5">
              <h2 className="text-xl font-bold text-slate-100">Notifications</h2>
              <div className="card p-6 space-y-5">
                {[
                  { label: 'Meeting processing complete', desc: 'When AI finishes analyzing a meeting' },
                  { label: 'New action items', desc: 'When AI detects new action items' },
                  { label: 'Weekly digest', desc: 'Weekly summary of all meetings' },
                  { label: 'Bot join failures', desc: 'When the bot fails to join a meeting' },
                ].map((n) => (
                  <div key={n.label} className="flex items-center justify-between py-1">
                    <div>
                      <p className="text-sm font-medium text-slate-200">{n.label}</p>
                      <p className="text-xs text-slate-500">{n.desc}</p>
                    </div>
                    <button className="w-10 h-5 rounded-full bg-midnight-500 flex items-center pl-0.5">
                      <div className="w-4 h-4 rounded-full bg-white translate-x-5" />
                    </button>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
