import React, { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function LogoutPage() {
  const navigate = useNavigate();
  const { authSource, logoutLocal } = useAuth();
  const isLoggingOutRef = useRef(false);

  useEffect(() => {
    const handleLogout = async () => {
      if (isLoggingOutRef.current) return;
      isLoggingOutRef.current = true;

      const currentSource = authSource || localStorage.getItem('auth_source');

      try {
        await fetch('/archive/api/logout', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          credentials: 'include',
        });
      } catch (err) {
        console.warn('[LogoutPage] Gagal menghubungi endpoint logout backend:', err);
      } finally {
        logoutLocal();

        if (currentSource === 'mysuka' || currentSource === 'sso') {
          window.location.href = 'https://mysuka.web.id';
        } else {
          navigate('/login', { replace: true });
        }
      }
    };

    handleLogout();
  }, [authSource, logoutLocal, navigate]);

  return (
    <div
      className="flex flex-col items-center justify-center py-20 space-y-3 min-h-[60vh]"
      style={{ color: 'var(--app-text-muted)', fontFamily: 'var(--app-font)' }}
    >
      <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--app-primary)' }} aria-hidden="true" />
      <p className="text-sm font-medium" style={{ color: 'var(--app-text)' }}>
        Mengakhiri sesi dan mengalihkan halaman...
      </p>
    </div>
  );
}
