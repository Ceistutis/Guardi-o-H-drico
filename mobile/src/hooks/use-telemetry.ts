import { useSyncExternalStore } from 'react';
import { subscribe, getSnapshot } from './telemetry-store';
export * from './telemetry-store';

export function useTelemetry() {
  return useSyncExternalStore(subscribe, getSnapshot, getSnapshot);
}
