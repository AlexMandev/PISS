import type { ReactNode } from 'react';
import type { DemandLevel } from '../api/types';
import { DEMAND_LEVEL } from '../lib/labels';
import { HistoricalDayPicker } from './HistoricalDayPicker';
import { PARAM_LIMITS, type ScenarioFormErrors, type ScenarioFormValue } from './scenarioForm';

interface ScenarioParamsFieldsProps {
  idPrefix: string;
  value: ScenarioFormValue;
  errors: ScenarioFormErrors;
  onChange: (value: ScenarioFormValue) => void;
  disabled?: boolean;
}

export function ScenarioParamsFields({ idPrefix, value, errors, onChange, disabled }: ScenarioParamsFieldsProps) {
  const set = <K extends keyof ScenarioFormValue>(key: K, next: ScenarioFormValue[K]) => onChange({ ...value, [key]: next });
  const id = (name: string) => `${idPrefix}-${name}`;

  return (
    <div className="form-grid">
      <Field id={id('name')} label="Име на сценария" error={errors.name} wide>
        <input
          id={id('name')}
          value={value.name}
          maxLength={120}
          disabled={disabled}
          onChange={(event) => set('name', event.target.value)}
        />
      </Field>
      <Field id={id('drones')} label="Дронове на хъб" error={errors.dronesPerHub} hint="Празно – според мрежата на сценария">
        <input
          id={id('drones')}
          type="number"
          min={PARAM_LIMITS.dronesPerHub.min}
          max={PARAM_LIMITS.dronesPerHub.max}
          step={1}
          placeholder="по хъбове"
          value={value.dronesPerHub}
          disabled={disabled}
          onChange={(event) => set('dronesPerHub', event.target.value)}
        />
      </Field>
      <Field id={id('wind')} label="Лимит на вятъра (пориви, м/с)" error={errors.windLimit}>
        <input
          id={id('wind')}
          type="number"
          min={PARAM_LIMITS.windLimit.min}
          max={PARAM_LIMITS.windLimit.max}
          step={0.5}
          value={value.windLimit}
          disabled={disabled}
          onChange={(event) => set('windLimit', event.target.value)}
        />
      </Field>
      <Field id={id('rain')} label="Лимит на валежа (мм/ч)" error={errors.rainLimit}>
        <input
          id={id('rain')}
          type="number"
          min={PARAM_LIMITS.rainLimit.min}
          max={PARAM_LIMITS.rainLimit.max}
          step={0.5}
          value={value.rainLimit}
          disabled={disabled}
          onChange={(event) => set('rainLimit', event.target.value)}
        />
      </Field>
      <Field id={id('demand')} label="Ниво на търсенето">
        <select
          id={id('demand')}
          value={value.demandLevel}
          disabled={disabled}
          onChange={(event) => set('demandLevel', event.target.value as DemandLevel)}
        >
          {(Object.keys(DEMAND_LEVEL) as DemandLevel[]).map((level) => (
            <option key={level} value={level}>
              {DEMAND_LEVEL[level]}
            </option>
          ))}
        </select>
      </Field>
      <Field id={id('seed')} label="Начално зърно на генератора" error={errors.seed} hint="Еднакво зърно дава еднакви поръчки">
        <input
          id={id('seed')}
          type="number"
          min={0}
          step={1}
          value={value.seed}
          disabled={disabled}
          onChange={(event) => set('seed', event.target.value)}
        />
      </Field>
      <Field
        id={id('day')}
        label="Метеорологични условия от исторически ден (2025 г.)"
        error={errors.historicalDate}
        hint="Данни от архива на Open-Meteo"
        wide
      >
        <HistoricalDayPicker
          id={id('day')}
          value={value.historicalDate}
          disabled={disabled}
          onChange={(next) => set('historicalDate', next)}
        />
      </Field>
    </div>
  );
}

interface FieldProps {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  wide?: boolean;
  children: ReactNode;
}

export function Field({ id, label, error, hint, wide, children }: FieldProps) {
  return (
    <div className={wide ? 'field field--wide' : 'field'}>
      <label htmlFor={id}>{label}</label>
      {children}
      {error ? <small className="field__error">{error}</small> : hint && <small className="field__hint">{hint}</small>}
    </div>
  );
}
