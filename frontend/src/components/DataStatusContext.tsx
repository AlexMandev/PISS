import { createContext, useContext, type ReactNode } from 'react';
import { getDataStatus } from '../api/rest';
import type { DataStatus } from '../api/types';
import { usePolling, type AsyncState } from '../hooks/usePolling';

const DATA_STATUS_POLL_MS = 60_000;

const DataStatusContext = createContext<AsyncState<DataStatus> | null>(null);

export function DataStatusProvider({ children }: { children: ReactNode }) {
  const state = usePolling(getDataStatus, [], { intervalMs: DATA_STATUS_POLL_MS });
  return <DataStatusContext.Provider value={state}>{children}</DataStatusContext.Provider>;
}

export function useDataStatus(): AsyncState<DataStatus> {
  const state = useContext(DataStatusContext);
  if (!state) throw new Error('useDataStatus must be used inside <DataStatusProvider>.');
  return state;
}
