import { useCallback, useEffect, useRef, useState } from "react";
import { getToken, notificationService } from "@/services/api";
import type { NotificationItem } from "@/types";

/** How often the bell refreshes its inbox when no socket event arrives. */
const POLL_INTERVAL_MS = 60_000;

export interface NotificationFilter {
  unreadOnly?: boolean;
  category?: string;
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

/**
 * Server-backed notification inbox for staff.
 *
 * The WebSocket stays as the low-latency signal (a queue event triggers an
 * immediate refetch), but the source of truth is `GET /api/notifications`.
 * Reloading the page or losing the socket no longer drops unread reminders.
 * Phase 27 adds category/unread filters, mark-unread and clear-read.
 */
export function useNotifications() {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connected, setConnected] = useState(false);
  const [filter, setFilterState] = useState<NotificationFilter>({});
  const filterRef = useRef<NotificationFilter>({});
  const socketRef = useRef<WebSocket | null>(null);

  const setFilter = useCallback((next: NotificationFilter) => {
    filterRef.current = next;
    setFilterState(next);
  }, []);

  const refresh = useCallback(async () => {
    if (!getToken()) return;
    const { unreadOnly, category } = filterRef.current;
    try {
      const [listResponse, countResponse] = await Promise.all([
        notificationService.list({
          limit: 50,
          unread_only: unreadOnly || undefined,
          category: category || undefined,
        }),
        notificationService.unreadCount(),
      ]);
      setNotifications(listResponse.data);
      setUnreadCount(countResponse.data.unread);
    } catch {
      // Keep the last known inbox on a transient network error; the next
      // poll or socket event will try again.
    }
  }, []);

  useEffect(() => {
    if (!getToken()) return;
    void refresh();
  }, [filter, refresh]);

  useEffect(() => {
    const token = getToken();
    if (!token) return;

    let closedByUs = false;
    let retryTimer: number | undefined;
    const pollTimer = window.setInterval(refresh, POLL_INTERVAL_MS);

    const connect = () => {
      const socket = new WebSocket(resolveSocketUrl(token));
      socketRef.current = socket;

      socket.onopen = () => {
        setConnected(true);
        // Catch anything that arrived while the socket was down.
        refresh();
      };

      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === "pong") return;
          // Any server event means the durable inbox may have changed.
          refresh();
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
      window.clearInterval(pollTimer);
      socketRef.current?.close();
      socketRef.current = null;
    };
  }, [refresh]);

  const markOneAsRead = useCallback(
    async (id: number) => {
      const target = notifications.find((item) => item.id === id);
      if (!target || target.is_read) return;
      try {
        const { data } = await notificationService.markRead(id);
        setNotifications((prev) =>
          filterRef.current.unreadOnly
            ? prev.filter((item) => item.id !== id)
            : prev.map((item) => (item.id === id ? data : item)),
        );
        setUnreadCount((prev) => Math.max(0, prev - 1));
      } catch {
        void refresh();
      }
    },
    [notifications, refresh],
  );

  const markOneAsUnread = useCallback(
    async (id: number) => {
      const target = notifications.find((item) => item.id === id);
      if (!target || !target.is_read) return;
      try {
        const { data } = await notificationService.markUnread(id);
        setNotifications((prev) =>
          prev.map((item) => (item.id === id ? data : item)),
        );
        setUnreadCount((prev) => prev + 1);
      } catch {
        void refresh();
      }
    },
    [notifications, refresh],
  );

  const markAllAsRead = useCallback(async () => {
    try {
      await notificationService.markAllRead();
      setUnreadCount(0);
      setNotifications((prev) =>
        filterRef.current.unreadOnly
          ? []
          : prev.map((item) => ({
              ...item,
              is_read: true,
              read_at: item.read_at ?? new Date().toISOString(),
            })),
      );
    } catch {
      void refresh();
    }
  }, [refresh]);

  const clearRead = useCallback(async () => {
    try {
      await notificationService.clearRead();
      setNotifications((prev) => prev.filter((item) => !item.is_read));
    } catch {
      void refresh();
    }
  }, [refresh]);

  const sendPing = useCallback(() => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: "ping" }));
    }
  }, []);

  return {
    notifications,
    unreadCount,
    connected,
    filter,
    setFilter,
    refresh,
    markOneAsRead,
    markOneAsUnread,
    markAllAsRead,
    clearRead,
    sendPing,
  };
}
