import { Link } from 'react-router-dom';
import { usePageTitle } from '../hooks/usePageTitle';

export default function NotFoundPage() {
  usePageTitle('Страницата не е намерена');
  return (
    <div className="page">
      <h1>Страницата не е намерена</h1>
      <p>
        Проверете адреса или се върнете към <Link to="/">наблюдението на мрежата</Link>.
      </p>
    </div>
  );
}
