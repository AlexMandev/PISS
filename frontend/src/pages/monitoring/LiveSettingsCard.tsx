import { useState, type FormEvent } from 'react';
import { getLiveNetwork, updateLiveSettings } from '../../api/rest';
import type { LiveSettings } from '../../api/types';
import { Field } from '../../components/ScenarioParamsFields';
import { PARAM_LIMITS } from '../../components/scenarioForm';
import { Card, ErrorNote, Loader, Note } from '../../components/ui';
import { useAction } from '../../hooks/useAction';
import { useAsync } from '../../hooks/usePolling';

interface LiveSettingsCardProps {
  fallback: LiveSettings | undefined;
  onSaved: () => void;
}

export function LiveSettingsCard({ fallback, onSaved }: LiveSettingsCardProps) {
  const network = useAsync(getLiveNetwork, []);
  const settings = network.data?.settings ?? fallback;

  return (
    <Card title="Лимити за полети">
      {settings ? (
        <SettingsForm
          key={network.data ? 'server' : 'fallback'}
          initial={settings}
          onSaved={(saved) => {
            if (network.data) network.setData({ ...network.data, settings: saved.settings });
            onSaved();
          }}
        />
      ) : network.error ? (
        <ErrorNote message={network.error} onRetry={network.reload} />
      ) : (
        <Loader />
      )}
    </Card>
  );
}

interface SettingsFormProps {
  initial: LiveSettings;
  onSaved: (saved: Awaited<ReturnType<typeof updateLiveSettings>>) => void;
}

function SettingsForm({ initial, onSaved }: SettingsFormProps) {
  const [wind, setWind] = useState(String(initial.wind_limit_ms));
  const [rain, setRain] = useState(String(initial.rain_limit_mmh));
  const [saved, setSaved] = useState(false);
  const save = useAction(updateLiveSettings);

  const windValue = Number(wind.replace(',', '.'));
  const rainValue = Number(rain.replace(',', '.'));
  const { windLimit: windRange, rainLimit: rainRange } = PARAM_LIMITS;
  const windError =
    wind.trim() === '' || !(windValue >= windRange.min && windValue <= windRange.max)
      ? `Допустимо: от ${windRange.min} до ${windRange.max} м/с.`
      : undefined;
  const rainError =
    rain.trim() === '' || !(rainValue >= rainRange.min && rainValue <= rainRange.max)
      ? `Допустимо: от ${rainRange.min} до ${rainRange.max} мм/ч.`
      : undefined;
  const changed = windValue !== initial.wind_limit_ms || rainValue !== initial.rain_limit_mmh;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (windError || rainError) return;
    const result = await save.run({ wind_limit_ms: windValue, rain_limit_mmh: rainValue });
    if (!result) return;
    setSaved(true);
    onSaved(result);
  };

  return (
    <form className="settings-form" onSubmit={(event) => void submit(event)}>
      <div className="form-grid">
        <Field id="live-wind" label="Пориви на вятъра до (м/с)" error={windError}>
          <input
            id="live-wind"
            type="number"
            min={windRange.min}
            max={windRange.max}
            step={0.5}
            value={wind}
            onChange={(event) => {
              setWind(event.target.value);
              setSaved(false);
            }}
          />
        </Field>
        <Field id="live-rain" label="Валеж до (мм/ч)" error={rainError}>
          <input
            id="live-rain"
            type="number"
            min={rainRange.min}
            max={rainRange.max}
            step={0.5}
            value={rain}
            onChange={(event) => {
              setRain(event.target.value);
              setSaved(false);
            }}
          />
        </Field>
      </div>
      <button type="submit" className="btn btn--primary" disabled={!changed || save.busy || !!windError || !!rainError}>
        {save.busy ? 'Запазване…' : 'Запази лимитите'}
      </button>
      {save.error && <ErrorNote message={save.error} />}
      {saved && !save.error && <Note tone="ok">Лимитите са запазени и важат за живия двойник.</Note>}
    </form>
  );
}
