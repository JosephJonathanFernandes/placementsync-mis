import { useEffect, useState, useCallback } from "react";
import { getToken } from "@/services/api";

interface NotificationMessage {
  type: string;
  [key: string]: any;
}

export function useNotifications() {
  const [notifications, setNotifications] = useState<NotificationMessage[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connected, setConnected] = useState(false);
  const [ws, setWs] = useState<WebSocket | null>(null);

  useEffect(() => {
    const token = getToken();
    if (!token) return;

    const ws = new WebSocket(
      `ws://localhost:8000/api/notifications/ws?token=${encodeURIComponent(token)}`
    );

    ws.onopen = () => {
      setConnected(true);
      console.log("WebSocket connected");
    };

    ws.onmessage = (event) => {
      try {
        const message: NotificationMessage = JSON.parse(event.data);
        setNotifications((prev) => [message, ...prev].slice(0, 50));
        if (message.type !== "pong") {
          setUnreadCount((prev) => prev + 1);
        }
      } catch (err) {
        console.error("Failed to parse WebSocket message:", err);
      }
    };

    ws.onclose = () => {
      setConnected(false);
      setWs(null);
      // Reconnect after 5 seconds
      setTimeout(() => {
        // Reconnection would need a new component mount or explicit call
      }, 5000);
    };

    ws.onerror = (error) => {
      console.error("WebSocket error:", error);
    };

    setWs(ws);

    return () => {
      ws.close();
    };
  }, []);

  const markAsRead = useCallback(() => {
    setUnreadCount(0);
    setNotifications([]);
  }, []);

  const sendPing = useCallback(() => {
    if (ws) {
      ws.send(JSON.stringify({ type: "ping" }));
    }
  }, [ws]);

  return {
    notifications,
    unreadCount,
    connected,
    markAsRead,
    sendPing,
  };
}
