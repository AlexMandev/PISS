import { useMemo } from 'react';
import type { Weather } from '../../api/types';
import { Chart } from '../../components/Chart';
import { AsyncContent, Badge, Card, Note, Stat } from '../../components/ui';
import type { AsyncState } from '../../hooks/usePolling';
import { fmtDateTime, fmtRelative, fmtTime, fmtUnit } from '../../lib/format';
import { forecastChartOption } from './forecastChart';

export function WeatherCard({ weather }: { weather: AsyncState<Weather> }) {
  return (
    <Card
      title="Метеорологични условия"
      actions={
        weather.data && (
          <Badge tone={weather.data.flyable_now ? 'ok' : 'error'}>
            {weather.data.flyable_now ? 'позволяват полети' : 'не позволяват полети'}
          </Badge>
        )
      }
    >
      <AsyncContent state={weather} loadingLabel="Зареждане на метеорологичните данни…">
        {(data) => <WeatherDetails weather={data} />}
      </AsyncContent>
    </Card>
  );
}

function WeatherDetails({ weather }: { weather: Weather }) {
  const { current, limits, forecast } = weather;
  const option = useMemo(() => forecastChartOption(forecast, limits), [forecast, limits]);
  const firstOverLimit = forecast.find(
    (hour) => hour.wind_gusts_ms > limits.wind_limit_ms || hour.precipitation_mm > limits.rain_limit_mmh,
  );

  return (
    <>
      {weather.stale && (
        <Note tone="warn">
          Данните не са обновени навреме (последно: {fmtDateTime(weather.updated_at)}). Показани са последните налични
          стойности.
        </Note>
      )}
      {current ? (
        <div className="stat-grid">
          <Stat label="Вятър" value={fmtUnit(current.wind_speed_ms, 'м/с')} />
          <Stat
            label="Пориви"
            value={fmtUnit(current.wind_gusts_ms, 'м/с')}
            hint={`лимит ${fmtUnit(limits.wind_limit_ms, 'м/с')}`}
            tone={current.wind_gusts_ms > limits.wind_limit_ms ? 'error' : undefined}
          />
          <Stat
            label="Валеж"
            value={fmtUnit(current.precipitation_mm, 'мм/ч')}
            hint={`лимит ${fmtUnit(limits.rain_limit_mmh, 'мм/ч')}`}
            tone={current.precipitation_mm > limits.rain_limit_mmh ? 'error' : undefined}
          />
          <Stat label="Температура" value={fmtUnit(current.temperature_c, '°C')} />
        </div>
      ) : (
        <Note tone="warn">Няма текущи метеорологични данни.</Note>
      )}
      {firstOverLimit && (
        <p className="muted">
          Прогноза: над лимита от {fmtDateTime(firstOverLimit.time)} ({fmtRelative(firstOverLimit.time)}).
        </p>
      )}
      {forecast.length > 0 && <Chart option={option} height={190} />}
      <p className="source-note">
        Обновено в {fmtTime(weather.updated_at)} ·{' '}
        <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">
          Weather data by Open-Meteo.com
        </a>{' '}
        (CC BY 4.0)
      </p>
    </>
  );
}
