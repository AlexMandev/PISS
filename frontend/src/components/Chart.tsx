import { lazy, Suspense } from 'react';
import type { EChartProps } from './EChart';
import { Loader } from './ui';

const EChart = lazy(() => import('./EChart'));

export function Chart(props: EChartProps) {
  return (
    <Suspense fallback={<Loader label="Зареждане на графиката…" />}>
      <EChart {...props} />
    </Suspense>
  );
}
