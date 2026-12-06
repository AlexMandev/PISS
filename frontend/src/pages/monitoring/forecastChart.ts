import type { EChartsCoreOption } from 'echarts/core';
import type { ForecastHour, LiveSettings } from '../../api/types';
import { fmtDayHour } from '../../lib/format';

export function forecastChartOption(forecast: ForecastHour[], limits: LiveSettings): EChartsCoreOption {
  return {
    animation: false,
    grid: { left: 40, right: 44, top: 36, bottom: 30 },
    legend: { top: 0, itemWidth: 14, textStyle: { fontSize: 11 } },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: forecast.map((hour) => fmtDayHour(hour.time)),
      axisLabel: { fontSize: 10, interval: 11 },
    },
    yAxis: [
      {
        type: 'value',
        name: 'м/с',
        nameTextStyle: { fontSize: 10 },
        axisLabel: { fontSize: 10 },
        max: (extent: { max: number }) => Math.ceil(Math.max(extent.max, limits.wind_limit_ms + 1)),
      },
      {
        type: 'value',
        name: 'мм',
        nameTextStyle: { fontSize: 10 },
        axisLabel: { fontSize: 10 },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: 'Пориви',
        type: 'line',
        showSymbol: false,
        data: forecast.map((hour) => hour.wind_gusts_ms),
        color: '#dc2626',
        markLine: {
          symbol: 'none',
          silent: true,
          lineStyle: { type: 'dashed', color: '#7f1d1d' },
          label: { formatter: `лимит ${limits.wind_limit_ms} м/с`, fontSize: 10, position: 'insideEndTop' },
          data: [{ yAxis: limits.wind_limit_ms }],
        },
      },
      {
        name: 'Вятър',
        type: 'line',
        showSymbol: false,
        data: forecast.map((hour) => hour.wind_speed_ms),
        color: '#2563eb',
      },
      {
        name: 'Валеж',
        type: 'bar',
        yAxisIndex: 1,
        data: forecast.map((hour) => hour.precipitation_mm),
        color: '#0891b2',
        barMaxWidth: 6,
      },
    ],
  };
}
