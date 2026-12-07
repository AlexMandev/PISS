import { getLiveKpis, getRecommendations, getWeather } from '../../api/rest';
import { LIVE_SCENARIO_ID } from '../../api/ogc';
import { usePageTitle } from '../../hooks/usePageTitle';
import { usePolling } from '../../hooks/usePolling';
import { FlightStatusCard } from './FlightStatusCard';
import { LiveKpisCard } from './LiveKpisCard';
import { LiveMap } from './LiveMap';
import { LiveOrdersCard } from './LiveOrdersCard';
import { LiveSettingsCard } from './LiveSettingsCard';
import { WeatherCard } from './WeatherCard';

const LIVE_KPIS_POLL_MS = 10_000;
const WEATHER_POLL_MS = 60_000;
const RECOMMENDATIONS_POLL_MS = 60_000;

export default function MonitoringPage() {
  usePageTitle('Наблюдение');
  const weather = usePolling(getWeather, [], { intervalMs: WEATHER_POLL_MS });
  const liveKpis = usePolling(getLiveKpis, [], { intervalMs: LIVE_KPIS_POLL_MS });
  const recommendations = usePolling((signal) => getRecommendations(LIVE_SCENARIO_ID, signal), [], {
    intervalMs: RECOMMENDATIONS_POLL_MS,
  });

  const refreshLiveState = () => {
    liveKpis.reload();
    recommendations.reload();
  };

  return (
    <div className="monitor">
      <LiveMap />
      <aside className="monitor__panel" aria-label="Състояние на мрежата">
        <FlightStatusCard liveKpis={liveKpis} recommendations={recommendations} onChanged={refreshLiveState} />
        <WeatherCard weather={weather} />
        <LiveKpisCard liveKpis={liveKpis} />
        <LiveOrdersCard />
        <LiveSettingsCard
          fallback={weather.data?.limits}
          onSaved={() => {
            weather.reload();
            recommendations.reload();
          }}
        />
      </aside>
    </div>
  );
}
