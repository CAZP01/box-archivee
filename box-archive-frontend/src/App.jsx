import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import DashboardLayout from './components/DashboardLayout';

import LoginPage from './pages/LoginPage';
import LogoutPage from './pages/LogoutPage';
import SSOCallbackPage from './pages/SSOCallbackPage';
import DashboardPage from './pages/DashboardPage';
import CourseDetailPage from './pages/CourseDetailPage';
import MeetingDetailPage from './pages/MeetingDetailPage';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter basename="/archive">
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/sso-callback" element={<SSOCallbackPage />} />
          <Route path="/logout" element={<LogoutPage />} />
          <Route
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/course/:idJadwal" element={<CourseDetailPage />} />
            <Route path="/meeting/:idPertemuan" element={<MeetingDetailPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}