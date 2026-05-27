'use client';

import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Check, Zap, Building2, Loader2, CreditCard, ExternalLink } from 'lucide-react';
import { api } from '@/lib/api';
import { useAuthStore } from '@/store';
import { cn } from '@/lib/utils';
import toast from 'react-hot-toast';

const PLANS = [
  {
    id: 'free',
    name: 'Free',
    price: '$0',
    period: 'forever',
    description: 'For individuals getting started',
    color: 'border-surface-5',
    features: [
      '5 hours/month recording',
      'Up to 10 meetings',
      'AI transcription',
      'Basic summaries',
      '30-day data retention',
      '1 team member',
    ],
    limitations: ['No AI Chat', 'No cross-meeting search', 'No automations'],
  },
  {
    id: 'pro',
    name: 'Pro',
    price: '$29',
    period: '/month',
    description: 'For teams that run on meetings',
    color: 'border-violet-600',
    highlight: true,
    features: [
      '100 hours/month recording',
      'Up to 200 meetings',
      'AI Chat with all meetings',
      'Cross-meeting search',
      'Automations (Slack, Jira, Notion, GitHub)',
      'Up to 10 team members',
      '1-year data retention',
      'AI coaching & engagement analytics',
      'Priority support',
    ],
  },
  {
    id: 'enterprise',
    name: 'Enterprise',
    price: 'Custom',
    period: '',
    description: 'For large teams & organizations',
    color: 'border-amber-600/50',
    features: [
      'Unlimited recording',
      'Unlimited meetings',
      'Unlimited team members',
      'All Pro features',
      'Custom integrations',
      'SSO / SAML',
      'Unlimited data retention',
      'Dedicated support',
      'SLA guarantee',
      'Custom AI models',
    ],
  },
];

export default function BillingPage() {
  const { org } = useAuthStore();
  const [features, setFeatures] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [checkoutLoading, setCheckoutLoading] = useState<string | null>(null);
  const [portalLoading, setPortalLoading] = useState(false);

  useEffect(() => {
    api.billing.features()
      .then((r) => setFeatures(r.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleUpgrade = async (tier: string) => {
    if (tier === 'enterprise') {
      window.open('mailto:sales@meetmind.ai?subject=Enterprise Inquiry', '_blank');
      return;
    }
    setCheckoutLoading(tier);
    try {
      const res = await api.billing.checkout({
        tier,
        success_url: `${window.location.origin}/dashboard/billing?success=true`,
        cancel_url: `${window.location.origin}/dashboard/billing`,
      });
      window.location.href = res.data.checkout_url;
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Billing unavailable — configure Stripe keys');
    } finally {
      setCheckoutLoading(null);
    }
  };

  const handlePortal = async () => {
    setPortalLoading(true);
    try {
      const res = await api.billing.portal(`${window.location.origin}/dashboard/billing`);
      window.location.href = res.data.portal_url;
    } catch {
      toast.error('Billing portal unavailable');
    } finally {
      setPortalLoading(false);
    }
  };

  const currentTier = org?.subscription_tier || 'free';
  const usagePct = features
    ? features.usage.meeting_minutes_limit === -1
      ? 0
      : Math.min(100, (features.usage.meeting_minutes_used / features.usage.meeting_minutes_limit) * 100)
    : 0;

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-8 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Billing & Plans</h1>
          <p className="text-slate-400 text-sm mt-0.5">Manage your subscription and usage</p>
        </div>
        {currentTier !== 'free' && (
          <button onClick={handlePortal} disabled={portalLoading} className="btn-secondary text-sm">
            {portalLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <CreditCard className="w-4 h-4" />}
            Manage Billing
          </button>
        )}
      </div>

      {/* Current plan summary */}
      {!loading && (
        <div className="card p-6 grid grid-cols-3 gap-6">
          <div>
            <p className="text-xs text-slate-500 mb-1">Current Plan</p>
            <p className="text-xl font-bold text-violet-300 capitalize">{currentTier}</p>
            <p className={cn('text-xs mt-1', org?.subscription_status === 'active' ? 'text-emerald-400' : 'text-amber-400')}>
              {org?.subscription_status}
            </p>
          </div>
          <div className="col-span-2">
            <p className="text-xs text-slate-500 mb-2">Recording Usage</p>
            <div className="flex items-center gap-3">
              <div className="flex-1 h-2.5 bg-surface-4 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${usagePct}%` }}
                  transition={{ duration: 1, ease: 'easeOut' }}
                  className={cn('h-full rounded-full', usagePct > 80 ? 'bg-rose-500' : 'bg-midnight-500')}
                />
              </div>
              <span className="text-xs text-slate-400 whitespace-nowrap">
                {features?.usage?.meeting_minutes_used ?? 0} /{' '}
                {features?.usage?.meeting_minutes_limit === -1 ? '∞' : features?.usage?.meeting_minutes_limit} min
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Plan cards */}
      <div className="grid lg:grid-cols-3 gap-5">
        {PLANS.map((plan, i) => {
          const isCurrent = currentTier === plan.id;
          const isHigher = ['free', 'pro', 'enterprise'].indexOf(plan.id) >
            ['free', 'pro', 'enterprise'].indexOf(currentTier);

          return (
            <motion.div
              key={plan.id}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.1 }}
              className={cn(
                'card p-6 flex flex-col relative',
                plan.highlight && 'border-violet-600 shadow-glow',
                plan.color
              )}
            >
              {plan.highlight && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                  <span className="badge bg-midnight-600 text-violet-200 text-[10px] px-3 shadow-glow-sm">
                    ⚡ MOST POPULAR
                  </span>
                </div>
              )}

              <div className="mb-5">
                <div className="flex items-center gap-2 mb-2">
                  {plan.id === 'pro' && <Zap className="w-4 h-4 text-violet-400" />}
                  {plan.id === 'enterprise' && <Building2 className="w-4 h-4 text-amber-400" />}
                  <h3 className="text-lg font-bold text-slate-100">{plan.name}</h3>
                </div>
                <div className="flex items-baseline gap-1">
                  <span className="text-3xl font-extrabold text-slate-100">{plan.price}</span>
                  {plan.period && <span className="text-slate-400 text-sm">{plan.period}</span>}
                </div>
                <p className="text-slate-400 text-xs mt-1">{plan.description}</p>
              </div>

              <ul className="flex-1 space-y-2.5 mb-6">
                {plan.features.map((f) => (
                  <li key={f} className="flex items-start gap-2.5 text-sm text-slate-300">
                    <Check className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
                    {f}
                  </li>
                ))}
              </ul>

              {isCurrent ? (
                <button disabled className="btn-secondary w-full justify-center opacity-60 cursor-default">
                  Current Plan
                </button>
              ) : isHigher ? (
                <button
                  onClick={() => handleUpgrade(plan.id)}
                  disabled={checkoutLoading === plan.id}
                  className={cn(
                    'w-full justify-center py-2.5',
                    plan.highlight ? 'btn-primary' : 'btn-secondary'
                  )}
                >
                  {checkoutLoading === plan.id ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : plan.id === 'enterprise' ? (
                    <>Contact Sales <ExternalLink className="w-3.5 h-3.5" /></>
                  ) : (
                    <>Upgrade to {plan.name}</>
                  )}
                </button>
              ) : (
                <button disabled className="btn-ghost w-full justify-center opacity-40 cursor-default text-sm">
                  Downgrade
                </button>
              )}
            </motion.div>
          );
        })}
      </div>

      {/* FAQ */}
      <div className="card p-6 space-y-4">
        <h3 className="text-sm font-semibold text-slate-300">Frequently Asked Questions</h3>
        {[
          { q: 'What counts as a meeting minute?', a: 'Recording minutes are counted from when the bot joins to when it leaves.' },
          { q: 'Can I cancel anytime?', a: 'Yes. Cancel anytime from the billing portal. Your plan stays active until the end of the billing period.' },
          { q: 'Is my meeting data secure?', a: 'Yes. All data is encrypted at rest and in transit. We never share your meeting content.' },
          { q: 'Do you offer discounts for startups?', a: 'Yes! Email us at hello@meetmind.ai for startup and non-profit discounts.' },
        ].map(({ q, a }) => (
          <div key={q} className="border-b border-[var(--border-subtle)] pb-4 last:border-0 last:pb-0">
            <p className="text-sm font-medium text-slate-200 mb-1">{q}</p>
            <p className="text-xs text-slate-400">{a}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
