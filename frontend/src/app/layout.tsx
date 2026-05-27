import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import localFont from 'next/font/local';
import { Toaster } from 'react-hot-toast';
import './globals.css';

const geistSans = localFont({
  src: [
    { path: '../../public/fonts/GeistVF.woff', weight: '100 900' },
  ],
  variable: '--font-geist-sans',
  display: 'swap',
  fallback: ['system-ui', 'sans-serif'],
});

const geistMono = localFont({
  src: [
    { path: '../../public/fonts/GeistMonoVF.woff', weight: '100 900' },
  ],
  variable: '--font-geist-mono',
  display: 'swap',
  fallback: ['monospace'],
});

export const metadata: Metadata = {
  title: { default: 'MeetMind — AI Meeting Intelligence', template: '%s | MeetMind' },
  description: 'Transform your meetings into organizational intelligence. AI-powered transcription, insights, and automation.',
  icons: { icon: '/favicon.ico' },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className={`${geistSans.variable} ${geistMono.variable} font-sans bg-surface-0 text-slate-100 antialiased`}>
        {children}
        <Toaster
          position="bottom-right"
          toastOptions={{
            style: {
              background: '#12122e',
              color: '#e2e8f0',
              border: '1px solid rgba(139,92,246,0.2)',
              borderRadius: '12px',
            },
            success: { iconTheme: { primary: '#10b981', secondary: '#12122e' } },
            error: { iconTheme: { primary: '#f43f5e', secondary: '#12122e' } },
          }}
        />
      </body>
    </html>
  );
}
