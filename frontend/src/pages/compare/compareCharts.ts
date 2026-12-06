import type { EChartsCoreOption } from 'echarts/core';
import type { Comparison } from '../../api/types';
import { valueAt, type KpiDefinition } from '../../lib/kpis';

const SERIES_COLORS = ['#64748b', '#2563eb', '#16a34a', '#ea580c', '#7c3aed', '#db2777', '#0891b2', '#ca8a04'];

const shortName = (name: string) => (name.length > 22 ? `${name.slice(0, 21)}…` : name);

export function kpiChartOption(def: KpiDefinition, comparison: Comparison): EChartsCoreOption {
  const scenarios = [comparison.baseline, ...comparison.scenarios];
  const { bars, unit } = def.chart;
  const target = def.chart.target(comparison.baseline.kpis);

  return {
    animation: false,
    grid: { left: 48, right: 16, top: 36, bottom: 28 },
    legend: { top: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: {
      type: 'category',
      data: bars.map((bar) => bar.label),
      axisLabel: { fontSize: 10, interval: 0, width: 260 / bars.length, overflow: 'break' },
    },
    yAxis: { type: 'value', name: unit, nameTextStyle: { fontSize: 10 }, axisLabel: { fontSize: 10 } },
    series: scenarios.map((scenario, index) => ({
      name: shortName(scenario.name),
      type: 'bar',
      color: SERIES_COLORS[index % SERIES_COLORS.length],
      data: bars.map((bar) => valueAt(scenario.kpis, bar.key)),
      ...(index === 0 && target !== null
        ? {
            markLine: {
              symbol: 'none',
              silent: true,
              lineStyle: { type: 'dashed', color: '#16a34a' },
              label: { formatter: 'цел', fontSize: 10, position: 'insideEndTop' },
              data: [{ yAxis: target }],
            },
          }
        : {}),
    })),
  };
}
