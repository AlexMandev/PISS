import { getScenarios } from '../api/rest';
import type { Scenario } from '../api/types';
import { useAsync } from '../hooks/usePolling';
import { SCENARIO_STATUS } from '../lib/labels';

interface ScenarioSelectProps {
  id: string;
  label: string;
  value: number;
  onChange: (id: number) => void;
}

const BASELINE_HINT = /базов|текущ/i;

const optionLabel = (scenario: Scenario) => {
  if (scenario.is_baseline) return BASELINE_HINT.test(scenario.name) ? scenario.name : `${scenario.name} (текуща мрежа)`;
  return scenario.status === 'done' ? scenario.name : `${scenario.name} – ${SCENARIO_STATUS[scenario.status]?.label ?? scenario.status}`;
};

export function ScenarioSelect({ id, label, value, onChange }: ScenarioSelectProps) {
  const scenarios = useAsync(getScenarios, []);
  const list = scenarios.data ?? [];
  const known = list.some((scenario) => scenario.id === value);

  return (
    <div className="inline-field">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={(event) => onChange(Number(event.target.value))}>
        {!known && <option value={value}>Сценарий №{value}</option>}
        {list.map((scenario) => (
          <option key={scenario.id} value={scenario.id}>
            {optionLabel(scenario)}
          </option>
        ))}
      </select>
      {scenarios.error && <small className="field__error">Списъкът със сценарии не е достъпен.</small>}
    </div>
  );
}
