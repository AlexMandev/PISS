import type { ReactNode } from 'react';
import { Spinner } from '../components/ui';
import { fmtNumber } from '../lib/format';
import { SwatchIcon, type Swatch } from './Legend';

export interface LayerToggle {
  key: string;
  label: string;
  swatch: Swatch;
  visible: boolean;
  loading?: boolean;
  error?: string | null;
  count?: number;
  legend?: ReactNode;
}

interface LayerPanelProps {
  items: LayerToggle[];
  onToggle: (key: string) => void;
  title?: string;
}

export function LayerPanel({ items, onToggle, title = 'Слоеве' }: LayerPanelProps) {
  return (
    <details className="layer-panel" open>
      <summary>{title}</summary>
      <ul>
        {items.map((item) => (
          <li key={item.key}>
            <label className="layer-panel__item">
              <input type="checkbox" checked={item.visible} onChange={() => onToggle(item.key)} />
              <SwatchIcon swatch={item.swatch} />
              <span className="layer-panel__label">{item.label}</span>
              <LayerStatus item={item} />
            </label>
            {item.visible && item.legend && <div className="layer-panel__legend">{item.legend}</div>}
          </li>
        ))}
      </ul>
    </details>
  );
}

function LayerStatus({ item }: { item: LayerToggle }) {
  if (item.error) {
    return (
      <span className="layer-panel__error" title={item.error}>
        грешка
      </span>
    );
  }
  if (item.loading && item.count === undefined) return <Spinner small />;
  if (item.count === undefined) return null;
  return <span className="layer-panel__count">{fmtNumber(item.count, 0)}</span>;
}
