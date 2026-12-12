import { AppStateProvider } from './state/AppState.jsx';
import { useRoute } from './state/router.js';
import HomePage from './pages/HomePage.jsx';
import PlannerPage from './pages/PlannerPage.jsx';
import ResultPage from './pages/ResultPage.jsx';
import ReportPage from './pages/ReportPage.jsx';

function Routes() {
  const { path, params } = useRoute();
  if (path === 'plan') return <PlannerPage />;
  if (path === 'result') return <ResultPage />;
  if (path === 'plan-view') return <ResultPage planId={params[0]} />;
  if (path === 'report') return <ReportPage />;
  return <HomePage />;
}

export default function App() {
  return (
    <AppStateProvider>
      <Routes />
    </AppStateProvider>
  );
}
