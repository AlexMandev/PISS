import { lazy } from 'react';
import { Route, Routes } from 'react-router-dom';
import { DataStatusProvider } from './components/DataStatusContext';
import { Layout } from './components/Layout';
import MonitoringPage from './pages/monitoring/MonitoringPage';

const ScenariosPage = lazy(() => import('./pages/scenarios/ScenariosPage'));
const ScenarioPage = lazy(() => import('./pages/scenario/ScenarioPage'));
const ComparePage = lazy(() => import('./pages/compare/ComparePage'));
const RecommendationsPage = lazy(() => import('./pages/recommendations/RecommendationsPage'));
const ReportPage = lazy(() => import('./pages/report/ReportPage'));
const DataPage = lazy(() => import('./pages/data/DataPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));

export function App() {
  return (
    <DataStatusProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<MonitoringPage />} />
          <Route path="scenarios" element={<ScenariosPage />} />
          <Route path="scenarios/:id" element={<ScenarioPage />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path="recommendations" element={<RecommendationsPage />} />
          <Route path="report" element={<ReportPage />} />
          <Route path="data" element={<DataPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </DataStatusProvider>
  );
}
