import { useCallback, useEffect, useRef, useState } from 'react';

import { ApiError } from './api';

export type QueryStatus = 'loading' | 'error' | 'ready';

export interface ApiQueryState<T> {
  status: QueryStatus;
  data: T | null;
  error: string | null;
  errorStatus: number | null;
  reload: () => void;
}

/**
 * Run an API loader and track loading, empty and error states. The previous
 * data stays visible while a new page or filter loads; pass a fresh loader
 * through `deps` (AbortController cancels stale requests automatically).
 */
export function useApiQuery<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: readonly unknown[],
): ApiQueryState<T> {
  const [status, setStatus] = useState<QueryStatus>('loading');
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [nonce, setNonce] = useState(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    const controller = new AbortController();
    setStatus('loading');
    setError(null);
    setErrorStatus(null);

    loaderRef
      .current(controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        setData(result);
        setStatus('ready');
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setData(null);
        setError(caught instanceof Error ? caught.message : 'The request did not complete.');
        setErrorStatus(caught instanceof ApiError ? caught.status : null);
        setStatus('error');
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);

  return { status, data, error, errorStatus, reload };
}

/** Return a value after it stops changing for `delayMs`. */
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);

  return debounced;
}
