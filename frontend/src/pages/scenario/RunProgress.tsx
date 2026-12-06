import { useEffect, useState } from 'react';
import { Spinner } from '../../components/ui';

export function RunProgress({ startedAt }: { startedAt: string }) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const started = Date.parse(startedAt);
  const elapsed = Number.isNaN(started) ? null : Math.max(0, Math.round((now - started) / 1000));

  return (
    <div className="run-progress" role="status">
      <div className="run-progress__text">
        <Spinner small /> Симулацията се изпълнява{elapsed !== null && ` – ${elapsed} s`}. Обикновено отнема 5–40 s.
      </div>
      <div className="progress progress--indeterminate">
        <span />
      </div>
    </div>
  );
}
