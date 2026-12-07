import { Link } from 'react-router-dom';
import { SOURCE_STATUS } from '../lib/labels';
import { useDataStatus } from './DataStatusContext';

export function DataStatusBanner() {
  const { data, error } = useDataStatus();
  const problems = data?.sources.filter((source) => source.status === 'stale' || source.status === 'error') ?? [];

  if (error && !data) {
    return (
      <div className="banner banner--error no-print" role="alert">
        Няма връзка с услугата на двойника ({error}). Данните на страниците може да липсват.
      </div>
    );
  }
  if (problems.length === 0) return null;

  return (
    <div className="banner banner--warn no-print" role="status">
      <strong>Някои източници на данни не са актуални:</strong>{' '}
      {problems.map((source) => `${source.name} (${SOURCE_STATUS[source.status].label})`).join(', ')}. Системата
      работи с последните запазени данни. <Link to="/data">Подробности</Link>
    </div>
  );
}
