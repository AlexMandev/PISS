import { useCallback, useEffect, useRef, useState, type DependencyList } from 'react';
import { errorStatus, errorText, isAbortError } from '../api/http';

export interface AsyncState<T> {
  data: T | undefined;
  error: string | null;
  errorStatus: number | null;
  loading: boolean;
  reload: () => void;
  setData: (data: T) => void;
}

interface PollingOptions {
  intervalMs?: number | null;
  enabled?: boolean;
}

type Fetcher<T> = (signal: AbortSignal) => Promise<T>;

// Keeps the last good data when a later request fails, so a flaky backend never blanks the UI.
export function usePolling<T>(
  fetcher: Fetcher<T>,
  deps: DependencyList,
  { intervalMs = null, enabled = true }: PollingOptions = {},
): AsyncState<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<{ message: string; status: number | null } | null>(null);
  const [loading, setLoading] = useState(enabled);
  const fetcherRef = useRef(fetcher);
  const reloadRef = useRef<() => void>(() => undefined);

  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  // Data fetched for other inputs (e.g. another scenario) must not be shown as if it were current.
  useEffect(
    () => () => {
      setData(undefined);
      setError(null);
    },
    deps,
  );

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      reloadRef.current = () => undefined;
      return;
    }
    let cancelled = false;
    let generation = 0;
    let fetchedOnce = false;
    let timer: number | undefined;
    let controller: AbortController | undefined;

    const isCurrent = (gen: number) => !cancelled && gen === generation;

    const schedule = (gen: number) => {
      if (intervalMs != null && isCurrent(gen)) timer = window.setTimeout(() => void run(gen), intervalMs);
    };

    const run = async (gen: number) => {
      if (fetchedOnce && intervalMs != null && document.hidden) {
        schedule(gen);
        return;
      }
      controller = new AbortController();
      setLoading(true);
      try {
        const result = await fetcherRef.current(controller.signal);
        if (!isCurrent(gen)) return;
        setData(result);
        setError(null);
      } catch (caught) {
        if (!isCurrent(gen) || isAbortError(caught)) return;
        setError({ message: errorText(caught), status: errorStatus(caught) });
      } finally {
        if (isCurrent(gen)) {
          fetchedOnce = true;
          setLoading(false);
          schedule(gen);
        }
      }
    };

    reloadRef.current = () => {
      generation += 1;
      window.clearTimeout(timer);
      controller?.abort();
      void run(generation);
    };
    void run(generation);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller?.abort();
    };
  }, [...deps, intervalMs, enabled]);

  const reload = useCallback(() => reloadRef.current(), []);

  return {
    data,
    error: error?.message ?? null,
    errorStatus: error?.status ?? null,
    loading,
    reload,
    setData,
  };
}

export function useAsync<T>(fetcher: Fetcher<T>, deps: DependencyList, options: { enabled?: boolean } = {}) {
  return usePolling(fetcher, deps, options);
}
