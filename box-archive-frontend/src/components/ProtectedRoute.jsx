import React, { useEffect } from 'react';
import { Navigate, useLocation, Outlet } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  const isProduction = import.meta.env.PROD || import.meta.env.VITE_ENV === 'production';

  useEffect(() => {
    if (!loading && !isAuthenticated && isProduction) {
      const currentPath = encodeURIComponent(location.pathname + location.search);
      window.location.href = `/archive/sso-start?next=${currentPath}`;
    }
  }, [loading, isAuthenticated, isProduction, location]);

  if (loading) {
    return (
      <div
        className="flex flex-col items-center justify-center min-h-[60vh] w-full py-12 space-y-3"
        style={{ color: 'var(--app-text-muted)', fontFamily: 'var(--app-font)' }}
      >
        <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--app-primary)' }} aria-hidden="true" />
        <p className="text-sm font-medium">Memverifikasi sesi My-SUKA SSO...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (isProduction) {
      return (
        <div
          className="flex flex-col items-center justify-center min-h-[60vh] w-full py-12 space-y-3"
          style={{ color: 'var(--app-text-muted)', fontFamily: 'var(--app-font)' }}
        >
          <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--app-primary)' }} aria-hidden="true" />
          <p className="text-sm font-medium">Mengalihkan ke Portal Login My-SUKA...</p>
        </div>
      );
    }
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children ? children : <Outlet />;
}
