import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAndRunScenario } from '../../api/rest';
import type { ScenarioParams } from '../../api/types';
import { LIVE_SCENARIO_ID } from '../../api/ogc';
import { ScenarioParamsFields } from '../../components/ScenarioParamsFields';
import { hasErrors, parseFormValue, toFormValue } from '../../components/scenarioForm';
import { Card, ErrorNote } from '../../components/ui';
import { useAction } from '../../hooks/useAction';

interface NewScenarioFormProps {
  defaultName: string;
  baselineParams: ScenarioParams;
  onCancel: () => void;
}

export function NewScenarioForm({ defaultName, baselineParams, onCancel }: NewScenarioFormProps) {
  const navigate = useNavigate();
  const [value, setValue] = useState(() => toFormValue(defaultName, baselineParams));
  const [touched, setTouched] = useState(false);
  const { name, params, errors } = parseFormValue(value);
  const create = useAction(createAndRunScenario);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setTouched(true);
    if (hasErrors(errors)) return;
    const created = await create.run({ name, base_id: LIVE_SCENARIO_ID, params });
    if (created) navigate(`/scenarios/${created.id}`);
  };

  return (
    <Card title="Нов сценарий" className="card--highlight">
      <p className="muted">
        Стойностите са взети от базовия сценарий. Мрежата (хъбове и шкафчета) се копира от текущата и може да се промени
        на картата след създаването.
      </p>
      <form onSubmit={(event) => void submit(event)}>
        <ScenarioParamsFields
          idPrefix="new"
          value={value}
          errors={touched ? errors : {}}
          disabled={create.busy}
          onChange={setValue}
        />
        {create.error && <ErrorNote message={create.error} />}
        <div className="form-actions">
          <button type="submit" className="btn btn--primary" disabled={create.busy}>
            {create.busy ? 'Създаване…' : 'Създай и стартирай'}
          </button>
          <button type="button" className="btn" onClick={onCancel} disabled={create.busy}>
            Отказ
          </button>
        </div>
      </form>
    </Card>
  );
}
