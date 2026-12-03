import { createBrowserRouter } from 'react-router-dom';
import AppLayout from './layout/AppLayout';
import ProtectedRoute from './auth/ProtectedRoute';
import RequireAdmin from './auth/RequireAdmin';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import DrawingsPage from './pages/DrawingsPage';
import DrawingDetailPage from './pages/DrawingDetailPage';
import SearchPage from './pages/SearchPage';
import MatchReportPage from './pages/MatchReportPage';
import SettingsPage from './pages/SettingsPage';
import AuditPage from './pages/AuditPage';
import UsersPage from './pages/UsersPage';
import NotFoundPage from './pages/NotFoundPage';

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    path: '/',
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'drawings', element: <DrawingsPage /> },
          { path: 'drawings/:id', element: <DrawingDetailPage /> },
          { path: 'search', element: <SearchPage /> },
          { path: 'matches/:id', element: <MatchReportPage /> },
          {
            path: 'settings',
            element: (
              <RequireAdmin>
                <SettingsPage />
              </RequireAdmin>
            ),
          },
          {
            path: 'audit',
            element: (
              <RequireAdmin>
                <AuditPage />
              </RequireAdmin>
            ),
          },
          {
            path: 'users',
            element: (
              <RequireAdmin>
                <UsersPage />
              </RequireAdmin>
            ),
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
