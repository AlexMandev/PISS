import { useState } from 'react';
import { getCollection, type CollectionId } from '../api/ogc';
import { useAsync } from './usePolling';

// Heavy layers that start hidden are only requested once the user turns them on.
export function useCollection<C extends CollectionId>(
  collection: C,
  visible: boolean,
  filters: Record<string, string | number> = {},
) {
  const [requested, setRequested] = useState(visible);
  if (visible && !requested) setRequested(true);
  const filterKey = JSON.stringify(filters);
  return useAsync((signal) => getCollection(collection, filters, signal), [collection, filterKey], {
    enabled: requested,
  });
}
