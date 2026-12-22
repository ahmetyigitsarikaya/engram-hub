import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch } from "../api";
import type { DownloadStatusResponse } from "../types";

interface UseDownloadStatusResult {
  status: DownloadStatusResponse | null;
  error: string;
  checking: boolean;
  refresh: () => void;
  checkNow: () => Promise<void>;
}

function isTerminal(job: DownloadStatusResponse["last"]): boolean {
  return Boolean(job && job.finished_at && job.status !== "running" && job.status !== "queued");
}

export function useDownloadStatus(onJobFinished: () => void): UseDownloadStatusResult {
  const [status, setStatus] = useState<DownloadStatusResponse | null>(null);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [pollNonce, setPollNonce] = useState(0);

  const initializedRef = useRef(false);
  const prevActiveJobIdRef = useRef<string | null>(null);
  const seenLastJobIdRef = useRef<string | null>(null);
  const onJobFinishedRef = useRef(onJobFinished);

  useEffect(() => {
    onJobFinishedRef.current = onJobFinished;
  }, [onJobFinished]);

  const fetchOnce = useCallback(async (): Promise<DownloadStatusResponse | null> => {
    try {
      const data = await apiFetch<DownloadStatusResponse>("/api/store/downloads/status");
      const activeId = data.active?.job_id ?? null;
      const prevActiveId = prevActiveJobIdRef.current;
      const last = data.last;
      const finishedTransition = Boolean(prevActiveId && !activeId && last && last.job_id === prevActiveId);
      const unseenFinished = Boolean(
        initializedRef.current &&
          !activeId &&
          isTerminal(last) &&
          last &&
          last.job_id !== seenLastJobIdRef.current,
      );

      if (finishedTransition || unseenFinished) {
        onJobFinishedRef.current();
      }

      prevActiveJobIdRef.current = activeId;
      if (!activeId && last) {
        seenLastJobIdRef.current = last.job_id;
      }
      initializedRef.current = true;

      setError("");
      setStatus(data);
      return data;
    } catch (err) {
      setError(err instanceof Error ? err.message : "request failed");
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;

    async function loop() {
      const data = await fetchOnce();
      if (cancelled) return;
      timer = window.setTimeout(loop, data?.active ? 1200 : 7000);
    }

    void loop();
    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [fetchOnce, pollNonce]);

  const refresh = useCallback(() => {
    setPollNonce((nonce) => nonce + 1);
  }, []);

  const checkNow = useCallback(async () => {
    setChecking(true);
    try {
      await fetchOnce();
    } finally {
      setChecking(false);
      setPollNonce((nonce) => nonce + 1);
    }
  }, [fetchOnce]);

  return { status, error, checking, refresh, checkNow };
}
