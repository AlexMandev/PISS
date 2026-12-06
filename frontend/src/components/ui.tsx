import type { ReactNode } from 'react';
import type { AsyncState } from '../hooks/usePolling';
import type { Tone } from '../lib/labels';

export function Badge({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`badge badge--${tone}`}>{children}</span>;
}

export function Spinner({ small = false }: { small?: boolean }) {
  return <span className={small ? 'spinner spinner--small' : 'spinner'} aria-hidden="true" />;
}

export function Loader({ label = 'Зареждане…' }: { label?: string }) {
  return (
    <div className="loader" role="status">
      <Spinner /> {label}
    </div>
  );
}

export function Note({ tone = 'info', children }: { tone?: Tone; children: ReactNode }) {
  return (
    <div className={`note note--${tone}`} role={tone === 'error' ? 'alert' : undefined}>
      {children}
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Note tone="error">
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="btn btn--small" onClick={onRetry}>
          Опитай отново
        </button>
      )}
    </Note>
  );
}

interface CardProps {
  title?: ReactNode;
  actions?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function Card({ title, actions, className, children }: CardProps) {
  return (
    <section className={className ? `card ${className}` : 'card'}>
      {(title || actions) && (
        <header className="card__header">
          {title && <h2 className="card__title">{title}</h2>}
          {actions && <div className="card__actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

interface StatProps {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
  tone?: Tone;
}

export function Stat({ label, value, hint, tone }: StatProps) {
  return (
    <div className={tone ? `stat stat--${tone}` : 'stat'}>
      <div className="stat__label">{label}</div>
      <div className="stat__value">{value}</div>
      {hint && <div className="stat__hint">{hint}</div>}
    </div>
  );
}

interface AsyncContentProps<T> {
  state: AsyncState<T>;
  loadingLabel?: string;
  children: (data: T) => ReactNode;
}

export function AsyncContent<T>({ state, loadingLabel, children }: AsyncContentProps<T>) {
  if (state.data !== undefined) {
    return (
      <>
        {state.error && (
          <ErrorNote message={`${state.error} Показани са последните получени данни.`} onRetry={state.reload} />
        )}
        {children(state.data)}
      </>
    );
  }
  if (state.error) return <ErrorNote message={state.error} onRetry={state.reload} />;
  return <Loader label={loadingLabel} />;
}
