"use client";

import { useEffect, useRef, useState, useCallback } from "react";

export interface EvalProgressData {
  run_id: string;
  status: string;
  total: number;
  completed: number;
  failed: number;
  current_scenario: string;
  current_model: string;
  results: {
    result_id: string;
    scenario: string;
    model: string;
    status: string;
    score: number | null;
    pass_fail: string | null;
  }[];
  updated_at: string;
}

export function useEvalProgress(runId: string | null) {
  const [progress, setProgress] = useState<EvalProgressData | null>(null);
  const [connected, setConnected] = useState(false);
  const [done, setDone] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  const disconnect = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    if (!runId) return;

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const es = new EventSource(`${apiUrl}/api/evals/runs/${runId}/stream`);
    esRef.current = es;

    es.onopen = () => setConnected(true);

    es.onmessage = (event) => {
      try {
        const data: EvalProgressData = JSON.parse(event.data);
        setProgress(data);
      } catch {
        // ignore parse errors
      }
    };

    es.addEventListener("done", (event) => {
      try {
        const data: EvalProgressData = JSON.parse((event as MessageEvent).data);
        setProgress(data);
      } catch {
        // ignore
      }
      setDone(true);
      es.close();
      setConnected(false);
    });

    es.addEventListener("timeout", () => {
      setDone(true);
      es.close();
      setConnected(false);
    });

    es.onerror = () => {
      setConnected(false);
    };

    return () => {
      es.close();
      esRef.current = null;
    };
  }, [runId]);

  return { progress, connected, done, disconnect };
}
