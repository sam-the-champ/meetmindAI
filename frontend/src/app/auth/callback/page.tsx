'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Loader2, Mic } from 'lucide-react';
import { api } from '@/lib/api';
import { useAuthStore } from '@/store';
import toast from 'react-hot-toast';

export default function AuthCallbackPage() {
  const router = useRouter();
  const { setUser, setOrg } = useAuthStore();

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const accessToken = searchParams.get('access_token');
    const refreshToken = searchParams.get('refresh_token');

    if (!accessToken || !refreshToken) {
      toast.error('Authentication failed');
      router.replace('/auth/login');
      return;
    }

    async function finalize() {
      api.setTokens(accessToken!, refreshToken!);
      try {
        const [userRes, orgRes] = await Promise.all([
          api.auth.me(),
          api.org.get(),
        ]);
        setUser(userRes.data);
        setOrg(orgRes.data);
        toast.success('Signed in successfully!');
        router.replace('/dashboard');
      } catch {
        toast.error('Failed to load profile');
        router.replace('/auth/login');
      }
    }

    finalize();
  }, []);

  return (
    <div className="min-h-screen bg-surface-0 flex flex-col items-center justify-center gap-5">
      <div className="w-12 h-12 rounded-2xl bg-midnight-600 flex items-center justify-center shadow-glow">
        <Mic className="w-6 h-6 text-white" />
      </div>
      <div className="flex items-center gap-3">
        <Loader2 className="w-5 h-5 text-violet-500 animate-spin" />
        <span className="text-slate-400 text-sm">Completing sign in…</span>
      </div>
    </div>
  );
}
