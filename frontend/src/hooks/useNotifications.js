import { useCallback, useEffect, useRef, useState } from "react";
import { apiClient } from "../api/client";

export function useNotifications(enabled) {
  const [notifications, setNotifications] = useState([]);
  const [wsConnected, setWsConnected] = useState(false);
  const wsRef = useRef(null);

  const fetchNotifications = useCallback(async () => {
    if (!enabled) return;
    try {
      const res = await apiClient.get("/notifications/");
      setNotifications(res.data.data || []);
    } catch {
      // Transient fetch errors are retried on WS reconnect
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    fetchNotifications();

    (async () => {
      try {
        const ticketRes = await apiClient.post("/bff/auth/ws-ticket/");
        if (!active) return;
        const ticket = ticketRes.data.ticket;
        const proto = window.location.protocol === "https:" ? "wss" : "ws";
        const wsUrl = `${proto}://${window.location.host}/ws/notifications/?ticket=${encodeURIComponent(ticket)}`;
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => setWsConnected(true);
        ws.onclose = () => setWsConnected(false);
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === "notification") {
              setNotifications((prev) => [msg, ...prev.filter((n) => n.id !== msg.id)]);
            }
          } catch {
            // Ignore malformed frame
          }
        };
      } catch {
        setWsConnected(false);
      }
    })();

    return () => {
      active = false;
      wsRef.current?.close();
    };
  }, [enabled, fetchNotifications]);

  const markRead = async (id) => {
    await apiClient.post(`/notifications/${id}/read/`);
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  };

  const markAllRead = async () => {
    await apiClient.post("/notifications/mark-all-read/");
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return { notifications, setNotifications, unreadCount, wsConnected, fetchNotifications, markRead, markAllRead };
}
