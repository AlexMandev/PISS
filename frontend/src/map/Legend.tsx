import type { CSSProperties } from 'react';
import { fmtNumber } from '../lib/format';
import type { ColorStep } from './layerStyles';

export interface Swatch {
  kind: 'dot' | 'fill' | 'line' | 'dash';
  color: string;
}

export function SwatchIcon({ swatch }: { swatch: Swatch }) {
  return <span className={`swatch swatch--${swatch.kind}`} style={{ '--swatch': swatch.color } as CSSProperties} />;
}

export function KeyLegend({ items }: { items: { label: string; swatch: Swatch }[] }) {
  return (
    <ul className="legend">
      {items.map((item) => (
        <li key={item.label}>
          <SwatchIcon swatch={item.swatch} /> {item.label}
        </li>
      ))}
    </ul>
  );
}

export function StepLegend({ steps, unit }: { steps: ColorStep[]; unit: string }) {
  return (
    <ul className="legend legend--steps">
      {steps.map((step, index) => {
        const next = steps[index + 1];
        const range = next ? `${fmtNumber(step.from, 0)}–${fmtNumber(next.from, 0)}` : `≥ ${fmtNumber(step.from, 0)}`;
        return (
          <li key={step.from}>
            <SwatchIcon swatch={{ kind: 'fill', color: step.color }} /> {range} {unit}
          </li>
        );
      })}
    </ul>
  );
}
