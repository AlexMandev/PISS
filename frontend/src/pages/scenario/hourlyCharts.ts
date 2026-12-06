import type { EChartsCoreOption } from 'echarts/core';
import type { HourlyResult, ScenarioParams } from '../../api/types';

const hourLabel = (hour: number) => `${String(hour).padStart(2, '0')}:00`;

export function ordersChartOption(hourly: HourlyResult[]): EChartsCoreOption {
  return {
    animation: false,
    grid: { left: 44, right: 48, top: 40, bottom: 28 },
    legend: { top: 0, textStyle: { fontSize: 11 } },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: hourly.map((h) => hourLabel(h.hour)), axisLabel: { fontSize: 10 } },
    yAxis: [
      { type: 'value', name: 'поръчки', nameTextStyle: { fontSize: 10 }, axisLabel: { fontSize: 10 } },
      { type: 'value', name: 'мин.', nameTextStyle: { fontSize: 10 }, axisLabel: { fontSize: 10 }, splitLine: { show: false } },
    ],
    series: [
      { name: 'Поръчки', type: 'bar', data: hourly.map((h) => h.orders), color: '#94a3b8', barGap: '10%' },
      { name: 'Доставени', type: 'bar', data: hourly.map((h) => h.delivered), color: '#16a34a' },
      { name: 'Отказани', type: 'bar', data: hourly.map((h) => h.rejected), color: '#dc2626' },
      {
        name: 'Време с дрон',
        type: 'line',
        yAxisIndex: 1,
        data: hourly.map((h) => h.avg_drone_min),
        color: '#2563eb',
        connectNulls: true,
      },
      {
        name: 'Време с автомобил',
        type: 'line',
        yAxisIndex: 1,
        data: hourly.map((h) => h.avg_car_min),
        color: '#ea580c',
        lineStyle: { type: 'dashed' },
        connectNulls: true,
      },
    ],
  };
}

function groundedRanges(hourly: HourlyResult[]) {
  const ranges: [{ xAxis: string }, { xAxis: string }][] = [];
  let start: number | null = null;
  hourly.forEach((h, index) => {
    if (!h.flyable && start === null) start = index;
    const closes = start !== null && (h.flyable || index === hourly.length - 1);
    if (closes && start !== null) {
      const end = h.flyable ? index - 1 : index;
      ranges.push([{ xAxis: hourLabel(hourly[start].hour) }, { xAxis: hourLabel(hourly[end].hour) }]);
      start = null;
    }
  });
  return ranges;
}

export function weatherChartOption(hourly: HourlyResult[], params: ScenarioParams): EChartsCoreOption {
  return {
    animation: false,
    grid: { left: 44, right: 48, top: 40, bottom: 28 },
    legend: { top: 0, textStyle: { fontSize: 11 } },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: hourly.map((h) => hourLabel(h.hour)), axisLabel: { fontSize: 10 } },
    yAxis: [
      { type: 'value', name: 'м/с', nameTextStyle: { fontSize: 10 }, axisLabel: { fontSize: 10 } },
      { type: 'value', name: 'мм', nameTextStyle: { fontSize: 10 }, axisLabel: { fontSize: 10 }, splitLine: { show: false } },
    ],
    series: [
      {
        name: 'Пориви на вятъра',
        type: 'line',
        data: hourly.map((h) => h.wind_gusts_ms),
        color: '#dc2626',
        markLine: {
          symbol: 'none',
          silent: true,
          lineStyle: { type: 'dashed', color: '#7f1d1d' },
          label: { formatter: `лимит ${params.wind_limit_ms} м/с`, fontSize: 10, position: 'insideEndTop' },
          data: [{ yAxis: params.wind_limit_ms }],
        },
        markArea: {
          silent: true,
          itemStyle: { color: 'rgba(220, 38, 38, 0.08)' },
          label: { show: false },
          data: groundedRanges(hourly),
        },
      },
      {
        name: 'Валеж',
        type: 'bar',
        yAxisIndex: 1,
        data: hourly.map((h) => h.precipitation_mm),
        color: '#0891b2',
        barMaxWidth: 10,
      },
    ],
  };
}
