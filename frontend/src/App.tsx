import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { ToastProvider } from "./hooks/useToast";
import { AppShell } from "./layouts/AppShell";
import { LoginPage } from "./pages/LoginPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { HomePage } from "./pages/HomePage";
import { ProgrammeDashboardPage } from "./pages/ProgrammeDashboardPage";
import { EnrolmentPage } from "./pages/EnrolmentPage";
import { AttendanceCheckInPage } from "./pages/AttendanceCheckInPage";
import { HRReportsPage } from "./pages/HRReportsPage";
import { UsersManagementPage } from "./pages/UsersManagementPage";
import { SettingsPage } from "./pages/SettingsPage";

const ProtectedRoute: React.FC<{
  children: React.ReactNode;
  roles?: ("HR_ADMIN" | "TRAINER" | "STUDENT")[];
}> = ({ children, roles }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading Teknara Training Hub...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return <AppShell>{children}</AppShell>;
};

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ForgotPasswordPage />} />
            <Route path="/enrol/:token" element={<EnrolmentPage />} />
            <Route path="/attendance/:token" element={<AttendanceCheckInPage />} />

            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <HomePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/programmes/:slug"
              element={
                <ProtectedRoute>
                  <ProgrammeDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedRoute roles={["HR_ADMIN"]}>
                  <HRReportsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/users"
              element={
                <ProtectedRoute roles={["HR_ADMIN"]}>
                  <UsersManagementPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute roles={["HR_ADMIN"]}>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
