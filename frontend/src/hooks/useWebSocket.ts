"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { WSIncoming } from "@/lib/types";

export function useSandboxWS(sessionId: string | null) {
  const [connected, setConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<WSIncoming | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!sessionId) return;

    const wsUrl = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000")
      .replace("http://", "ws://")
      .replace("https://", "wss://");
    const ws = new WebSocket(`${wsUrl}/api/sandbox/ws/${sessionId}`);
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);

    ws.onmessage = (event) => {
      try {
        const data: WSIncoming = JSON.parse(event.data);
        setLastMessage(data);
      } catch {
        // ignore
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [sessionId]);

  const send = useCallback((data: Record<string, any>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  const sendMessage = useCallback(
    (content: string) => send({ type: "message", content }),
    [send],
  );

  const setSystemPrompt = useCallback(
    (content: string) => send({ type: "system_prompt", content }),
    [send],
  );

  const switchModel = useCallback(
    (model_config_id: string, model_name: string) =>
      send({ type: "switch_model", model_config_id, model_name }),
    [send],
  );

  const clearChat = useCallback(() => send({ type: "clear" }), [send]);

  return {
    connected,
    lastMessage,
    sendMessage,
    setSystemPrompt,
    switchModel,
    clearChat,
  };
}
