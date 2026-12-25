import * as Tooltip from '@radix-ui/react-tooltip';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import { AppShell } from '../components/layout/AppShell';
import { EntityReviewPage } from '../features/entity-review/EntityReviewPage';
import { EvidenceExplorerPage } from '../features/evidence/EvidenceExplorerPage';
import { EvidenceDetailPage } from '../features/evidence/EvidenceDetailPage';
import { DiscrepancyListPage } from '../features/discrepancies/DiscrepancyListPage';
import { DiscrepancyDetailPage } from '../features/discrepancies/DiscrepancyDetailPage';
import { ReportsPage } from '../features/reports/ReportsPage';
import { ReportDetailPage } from '../features/reports/ReportDetailPage';
import { OrganizationProcurementPage } from '../features/procurement/OrganizationProcurementPage';
import { NoticeDetailPage } from '../features/procurement/NoticeDetailPage';
import { NoticeSearchPage } from '../features/procurement/NoticeSearchPage';
import { NoticeTimelinePage } from '../features/procurement/NoticeTimelinePage';
import { ProcurementImportPage } from '../features/procurement/ProcurementImportPage';
import { ProcurementOverviewPage } from '../features/procurement/ProcurementOverviewPage';
import { OrganizationProfilePage } from '../features/organizations/OrganizationProfilePage';
import { OrganizationSearchPage } from '../features/organizations/OrganizationSearchPage';
import { OverviewPage } from '../features/overview/OverviewPage';
import { RelationshipGraphPage } from '../features/relationships/RelationshipGraphPage';
import { NAV_ITEMS } from './navigation';
import { NotFoundPage } from './NotFoundPage';
import { PendingModulePage } from './PendingModulePage';
import { AuthProvider } from './auth-context';
import { ProtectedRoute } from './ProtectedRoute';
import { LoginPage } from '../features/auth/LoginPage';
import { RegisterPage } from '../features/auth/RegisterPage';
import { ForgotPasswordPage } from '../features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '../features/auth/ResetPasswordPage';
import { VerifyEmailPage } from '../features/auth/VerifyEmailPage';
import { WorkspaceProvider, useWorkspace } from './workspace';

function WorkspaceShell() {
  const { workspace, loading } = useWorkspace();
  if (!workspace) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-muted">
        {loading ? 'Loading your workspaces…' : 'Your account has no workspace membership yet.'}
      </div>
    );
  }
  // Remount the shell and every page on a workspace switch so no stale data remains.
  return <AppShell key={workspace.id} />;
}

// Paths that render real pages instead of the planned-module preview.
const IMPLEMENTED_PATHS = new Set([
  '/overview',
  '/organizations',
  '/organizations/search',
  '/entity-review',
  '/relationships',
  '/procurement',
  '/procurement/notices',
  '/procurement/timeline',
  '/evidence',
  '/discrepancies',
  '/reports',
]);

const PENDING_PATHS = NAV_ITEMS.map((item) => item.href).filter(
  (href) => !IMPLEMENTED_PATHS.has(href),
);

export function App() {
  return (
    <AuthProvider>
      <WorkspaceProvider>
        <Tooltip.Provider delayDuration={250} skipDelayDuration={150}>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/verify-email" element={<VerifyEmailPage />} />
              <Route element={<ProtectedRoute />}>
                <Route element={<WorkspaceShell />}>
                  <Route index element={<Navigate to="/overview" replace />} />
              <Route path="/overview" element={<OverviewPage />} />
              <Route path="/organizations" element={<OrganizationSearchPage mode="directory" />} />
              <Route path="/organizations/search" element={<OrganizationSearchPage mode="search" />} />
              <Route path="/organizations/:organizationId" element={<OrganizationProfilePage />} />
              <Route path="/entity-review" element={<EntityReviewPage />} />
              <Route path="/relationships" element={<RelationshipGraphPage />} />
              <Route path="/evidence" element={<EvidenceExplorerPage />} />
              <Route path="/evidence/:evidenceId" element={<EvidenceDetailPage />} />
              <Route path="/discrepancies" element={<DiscrepancyListPage />} />
              <Route path="/discrepancies/:discrepancyId" element={<DiscrepancyDetailPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/reports/:reportId" element={<ReportDetailPage />} />
            <Route path="/procurement" element={<ProcurementOverviewPage />} />
            <Route path="/procurement/overview" element={<ProcurementOverviewPage />} />
            <Route path="/procurement/notices" element={<NoticeSearchPage />} />
            <Route path="/procurement/notices/:noticeId" element={<NoticeDetailPage />} />
            <Route path="/procurement/timeline" element={<NoticeTimelinePage />} />
            <Route path="/procurement/import" element={<ProcurementImportPage />} />
            <Route path="/organizations/:organizationId/procurement" element={<OrganizationProcurementPage />} />
              {PENDING_PATHS.map((path) => (
                <Route key={path} path={path} element={<PendingModulePage specKey={path} />} />
              ))}
              <Route path="*" element={<NotFoundPage />} />
                </Route>
              </Route>
            </Routes>
          </BrowserRouter>
        </Tooltip.Provider>
      </WorkspaceProvider>
    </AuthProvider>
  );
}
