import { useSearchParams } from 'react-router-dom';
import { LIVE_SCENARIO_ID } from '../api/ogc';

export function useScenarioParam(): [number, (id: number) => void] {
  const [params, setParams] = useSearchParams();
  const parsed = Number(params.get('scenario'));
  const id = Number.isInteger(parsed) && parsed > 0 ? parsed : LIVE_SCENARIO_ID;
  const setId = (next: number) => setParams(next === LIVE_SCENARIO_ID ? {} : { scenario: String(next) }, { replace: true });
  return [id, setId];
}
