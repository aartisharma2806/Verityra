import { useCallback, useEffect, useRef, useState } from 'react';

import { DEMO_OVERVIEW, type OverviewData } from './overviewData';

export type OverviewStatus = 'loading' | 'error' | 'empty' | 'ready';

export interface OverviewState {
  status: OverviewStatus;
  data: OverviewData | null;
  lastUpdated: Date | null;
  reload: () => void;
}

const DEMO_LOAD_DELAY_MS = 450;

/**
 * Loads the Milestone 1 demo snapshot.
 *
 * In development, `?previewState=error` and `?previewState=empty` let QA check
 * the failure and empty layouts. Production builds ignore those parameters.
 */
export function useOverviewData(workspaceId: string): OverviewState {
  const [status, setStatus] = useState<OverviewStatus>('loading');
  const [data, setData] = useState<OverviewData | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const requestId = useRef(0);

  const reload = useCallback(() => {
    const currentRequest = requestId.current + 1;
    requestId.current = currentRequest;
    setStatus('loading');

    const previewState = import.meta.env.DEV
      ? new URLSearchParams(window.location.search).get('previewState')
      : null;

    window.setTimeout(() => {
      if (requestId.current !== currentRequest) return;

      if (previewState === 'error') {
        setData(null);
        setStatus('error');
        return;
      }

      if (previewState === 'empty') {
        setData(null);
        setStatus('empty');
        return;
      }

      setData(DEMO_OVERVIEW);
      setLastUpdated(new Date());
      setStatus('ready');
    }, DEMO_LOAD_DELAY_MS);
  }, [workspaceId]);

  useEffect(() => {
    reload();
    return () => {
      // Invalidate the pending timer so a stale workspace cannot write state.
      requestId.current += 1;
    };
  }, [reload]);

  return { status, data, lastUpdated, reload };
}
