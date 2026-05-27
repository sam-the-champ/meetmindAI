/**
 * WebSocket hook for real-time meeting and org events.
 */

import { useEffect, useRef, useCallback } from 'react';
import { useMeetingsStore } from '@/store';
import { api } from '@/lib/api';

const WS_BASE = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';

type EventHandler = (event: any) => void;

export function useMeetingSocket(meetingId: string | null, onEvent: EventHandler) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<NodeJS.Timeout>();

  const connect = useCallback(() => {
    if (!meetingId) return;
    const token = api.getAccessToken();
    if (!token) return;

    const ws = new WebSocket(`${WS_BASE}/ws/meeting/${meetingId}?token=${token}`);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('[WS] Connected to meeting', meetingId);
    };

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        onEvent(data);
      } catch {}
    };

    ws.onclose = (e) => {
      if (e.code !== 4001) {
        // Reconnect after 3s unless unauthorized
        reconnectRef.current = setTimeout(connect, 3000);
      }
    };

    ws.onerror = () => ws.close();

    // Keepalive ping every 30s
    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'ping' }));
      }
    }, 30000);

    return () => clearInterval(ping);
  }, [meetingId, onEvent]);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  return wsRef;
}

export function useOrgSocket(orgId: string | null, onEvent: EventHandler) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<NodeJS.Timeout>();

  const connect = useCallback(() => {
    if (!orgId) return;
    const token = api.getAccessToken();
    if (!token) return;

    const ws = new WebSocket(`${WS_BASE}/ws/org/${orgId}?token=${token}`);
    wsRef.current = ws;

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        onEvent(data);
      } catch {}
    };

    ws.onclose = (e) => {
      if (e.code !== 4001) {
        reconnectRef.current = setTimeout(connect, 5000);
      }
    };

    ws.onerror = () => ws.close();

    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'ping' }));
      }
    }, 30000);

    return () => clearInterval(ping);
  }, [orgId, onEvent]);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  return wsRef;
}
