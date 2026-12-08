// src/App.jsx
import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';

import DashboardPage from './pages/DashboardPage';
import CourseDetailPage from './pages/CourseDetailPage';
import MeetingDetailPage from './pages/MeetingDetailPage';
import LoginPage from './pages/LoginPage';
import SSOCallbackPage from './pages/SSOCallbackPage';
import LogoutPage from './pages/LogoutPage';

function AppContent() {
  const { user, isAuthenticated, authSource } = useAuth();

  return (
    <div className="min-h-screen bg-gray-50 text-gray-800 font-sans">
      {isAuthenticated && (
        <header className="bg-white border-b border-gray-200 px-6 py-4 flex justify-between items-center sticky top-0 z-40 shadow-sm">
          <Link to="/dashboard" className="text-xl font-bold text-blue-600 flex items-center gap-2">
            <span>Box Archive</span>
          </Link>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">
              {user?.name || 'Pengguna'} (
              <strong className="capitalize text-blue-700">{user?.role || 'mahasiswa'}</strong>
              )
            </span>

            {authSource === 'mysuka' ? (
              <a
                href="https://mysuka.web.id/dashboard"
                className="text-xs bg-blue-50 hover:bg-blue-100 border border-blue-200 text-blue-700 font-medium px-3 py-1.5 rounded-lg transition flex items-center gap-1"
              >
                &larr; Kembali ke My-SUKA
              </a>
            ) : (
              <Link
                to="/logout"
                className="text-xs text-red-600 hover:bg-red-50 border border-red-200 font-medium px-3 py-1.5 rounded-lg transition"
              >
                Logout
              </Link>
            )}
          </div>
        </header>
      )}

      <main className="max-w-6xl mx-auto p-6">
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          
          <Route 
            path="/landing" 
            element={
              <div className="text-center py-16 space-y-4">
                <h1 className="text-3xl font-bold text-gray-800">Landing Page Superapp</h1>
                <p className="text-sm text-gray-500">Halaman ini disiapkan untuk integrasi landing page utama superapp.</p>
                <div className="flex justify-center gap-3">
                  <Link to="/login" className="px-4 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg text-sm font-medium">
                    Ke Halaman Login
                  </Link>
                  <Link to="/dashboard" className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium">
                    Buka Dashboard Box Archive &rarr;
                  </Link>
                </div>
              </div>
            } 
          />

          {/* Rute Publik */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/sso-callback" element={<SSOCallbackPage />} />
          <Route path="/logout" element={<LogoutPage />} />

          {/* Rute Internal (Terproteksi Autentikasi) */}
          <Route 
            path="/dashboard" 
            element={
              <ProtectedRoute>
                <DashboardPage user={user} />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/course/:idJadwal" 
            element={
              <ProtectedRoute>
                <CourseDetailPage userRole={user?.role} />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/meeting/:idPertemuan" 
            element={
              <ProtectedRoute>
                <MeetingDetailPage />
              </ProtectedRoute>
            } 
          />

          {/* Fallback 404 */}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Router basename="/archive">
        <AppContent />
      </Router>
    </AuthProvider>
  );
}