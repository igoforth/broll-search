"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";
import { QueryClient, useQueryClient } from "@tanstack/react-query";
import type { Job, JobList } from "./types";

export type SSEStatus = "connecting" | "connected" | "disconnected";

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled"]);
const RETRY_DELAY = 3000;

function isValidDate(v: string | null | undefined): v is string {
  return v != null && !isNaN(new Date(v).getTime()) && v.length > 0;
}

/** Merge SSE event into existing cached job, preferring non-null values. */
function mergeJob(existing: Job | undefined, incoming: Job): Job {
  if (!existing) return incoming;
  return {
    ...existing,
    ...incoming,
    started_at: isValidDate(incoming.started_at)
      ? incoming.started_at
      : isValidDate(existing.started_at)
        ? existing.started_at
        : null,
    completed_at: isValidDate(incoming.completed_at)
      ? incoming.completed_at
      : isValidDate(existing.completed_at)
        ? existing.completed_at
        : null,
  };
}

// ---------------------------------------------------------------------------
// Shared singleton for the all-jobs SSE stream
// ---------------------------------------------------------------------------

let _jobsES: EventSource | null = null;
let _jobsStatus: SSEStatus = "disconnected";
let _jobsRefCount = 0;
let _jobsRetry: ReturnType<typeof setTimeout> | undefined;
const _jobsListeners = new Set<() => void>();

function _notifyJobs() {
  for (const cb of _jobsListeners) cb();
}

function _connectJobs(qc: QueryClient) {
  if (_jobsES) return;

  _jobsStatus = "connecting";
  _notifyJobs();

  const es = new EventSource("/api/jobs/events");
  _jobsES = es;

  es.addEventListener("open", () => {
    _jobsStatus = "connected";
    _notifyJobs();
  });

  es.addEventListener("job_update", (e: MessageEvent) => {
    const data: Job = JSON.parse(e.data);

    qc.setQueryData<Job>(["job", data.job_id], (old) => mergeJob(old, data));

    qc.setQueryData<JobList>(["jobs", undefined], (old) => {
      if (!old) return old;
      const exists = old.jobs.some((j) => j.job_id === data.job_id);
      if (exists) {
        return {
          ...old,
          jobs: old.jobs.map((j) =>
            j.job_id === data.job_id ? mergeJob(j, data) : j,
          ),
        };
      }
      return { ...old, jobs: [data, ...old.jobs], total: old.total + 1 };
    });

    if (TERMINAL_STATUSES.has(data.status)) {
      qc.invalidateQueries({ queryKey: ["stats"] });
    }
  });

  es.addEventListener("error", () => {
    es.close();
    _jobsES = null;
    _jobsStatus = "disconnected";
    _notifyJobs();
    if (_jobsRefCount > 0) {
      _jobsRetry = setTimeout(() => _connectJobs(qc), RETRY_DELAY);
    }
  });
}

function _disconnectJobs() {
  clearTimeout(_jobsRetry);
  if (_jobsES) {
    _jobsES.close();
    _jobsES = null;
  }
  _jobsStatus = "disconnected";
  _notifyJobs();
}

function _subscribeJobs(cb: () => void) {
  _jobsListeners.add(cb);
  return () => {
    _jobsListeners.delete(cb);
  };
}

function _getJobsSnapshot(): SSEStatus {
  return _jobsStatus;
}

function _getJobsServerSnapshot(): SSEStatus {
  return "disconnected";
}

/**
 * Shared singleton SSE connection for all-jobs stream.
 * Multiple callers share one EventSource; connection is opened on first
 * mount and closed when the last consumer unmounts.
 */
export function useJobsSSE(): SSEStatus {
  const qc = useQueryClient();

  useEffect(() => {
    _jobsRefCount++;
    if (_jobsRefCount === 1) _connectJobs(qc);
    return () => {
      _jobsRefCount--;
      if (_jobsRefCount === 0) _disconnectJobs();
    };
  }, [qc]);

  return useSyncExternalStore(
    _subscribeJobs,
    _getJobsSnapshot,
    _getJobsServerSnapshot,
  );
}

// ---------------------------------------------------------------------------
// Per-job SSE stream (one EventSource per jobId)
// ---------------------------------------------------------------------------

/**
 * Connect to a single-job SSE endpoint and update React Query cache.
 * Returns connection status for controlling polling fallback.
 */
export function useJobSSE(jobId: string | null): SSEStatus {
  const qc = useQueryClient();
  const esRef = useRef<EventSource | null>(null);
  const retryRef = useRef<ReturnType<typeof setTimeout>>();
  const statusRef = useRef<SSEStatus>("disconnected");
  const listenersRef = useRef(new Set<() => void>());

  // Stable subscribe/getSnapshot for useSyncExternalStore
  const subscribe = useRef((cb: () => void) => {
    listenersRef.current.add(cb);
    return () => {
      listenersRef.current.delete(cb);
    };
  }).current;

  const getSnapshot = useRef(() => statusRef.current).current;
  const getServerSnapshot = useRef((): SSEStatus => "disconnected").current;

  useEffect(() => {
    if (!jobId) return;

    let cancelled = false;

    function setStatus(s: SSEStatus) {
      statusRef.current = s;
      for (const cb of listenersRef.current) cb();
    }

    function connect() {
      if (cancelled) return;

      setStatus("connecting");
      const es = new EventSource(`/api/jobs/${jobId}/events`);
      esRef.current = es;

      es.addEventListener("open", () => {
        if (!cancelled) setStatus("connected");
      });

      es.addEventListener("job_update", (e: MessageEvent) => {
        const data: Job = JSON.parse(e.data);

        qc.setQueryData<Job>(["job", jobId], (old) => mergeJob(old, data));

        qc.setQueryData<JobList>(["jobs", undefined], (old) => {
          if (!old) return old;
          return {
            ...old,
            jobs: old.jobs.map((j) =>
              j.job_id === data.job_id ? mergeJob(j, data) : j,
            ),
          };
        });

        if (TERMINAL_STATUSES.has(data.status)) {
          es.close();
          esRef.current = null;
          setStatus("disconnected");
          qc.invalidateQueries({ queryKey: ["jobs"] });
          qc.invalidateQueries({ queryKey: ["stats"] });
        }
      });

      es.addEventListener("error", () => {
        es.close();
        esRef.current = null;
        if (!cancelled) {
          setStatus("disconnected");
          retryRef.current = setTimeout(connect, RETRY_DELAY);
        }
      });
    }

    connect();

    return () => {
      cancelled = true;
      clearTimeout(retryRef.current);
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
      statusRef.current = "disconnected";
    };
  }, [jobId, qc]);

  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
