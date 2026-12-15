import { useEffect, useState, useCallback, useRef } from "react";
import { getToken } from "@/services/api";

interface NotificationMessage {
  type: string;
  message?: string;
  timestamp?: string;
  [key: string]: any;
}

/**
 * Resolve the notification WebSocket URL.
 *
 * In development Vite serves the SPA on :5173 and proxies /api to the backend,
 * so the socket must point at the backend host directly. In production the SPA
 * and API share an origin, so the page protocol/host is correct. An explicit
 * VITE_WS_URL always wins.
 */
function resolveSocketUrl(token: string): string {
  const override = import.meta.env.VITE_WS_URL as string | undefined;
  if (override) {
    return `${override.replace(/\/$/, "")}/api/notifications/ws?token=${encodeURIComponent(token)}`;
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const isDev = window.location.port === "5173";

  if (isDev) {
    const devHost =
      (import.meta.env.VITE_DEV_API_HOST as string | undefined) ?? "localhost:8000";
    return `ws://${devHost}/api/notifications/ws?token=${encodeURIComponent(token)}`;
  }

  return `${protocol}//${window.location.host}/api/notifications/ws?token=${encodeURIComponent(token)}`;
}

export function useNotifications() {
  const [notifications, setNotifications] = useState<NotificationMessage[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const token = getToken();
    if (!token) return;

    let closedByUs = false;
    let retryTimer: number | undefined;

    const connect = () => {
      const socket = new WebSocket(resolveSocketUrl(token));
      socketRef.current = socket;

      socket.onopen = () => setConnected(true);

      socket.onmessage = (event) => {
        try {
          const message: NotificationMessage = JSON.parse(event.data);
          if (message.type === "pong") return;
          setNotifications((prev) => [message, ...prev].slice(0, 50));
          setUnreadCount((prev) => prev + 1);
        } catch (err) {
          console.error("Failed to parse WebSocket message:", err);
        }
      };

      socket.onclose = () => {
        setConnected(false);
        socketRef.current = null;
        if (!closedByUs) {
          retryTimer = window.setTimeout(connect, 5000);
        }
      };

      socket.onerror = () => {
        // onclose fires next and schedules the retry.
        socket.close();
      };
    };

    connect();

    return () => {
      closedByUs = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, []);

  const markAsRead = useCallback(() => {
    setUnreadCount(0);
    setNotifications([]);
  }, []);

  const sendPing = useCallback(() => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: "ping" }));
    }
  }, []);

  return {
    notifications,
    unreadCount,
    connected,
    markAsRead,
    sendPing,
  };
}
