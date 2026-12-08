import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function LogoutPage() {
  const navigate = useNavigate();
  const { authSource, logoutLocal } = useAuth();

  useEffect(() => {
    const currentSource = authSource || localStorage.getItem('auth_source');

    logoutLocal();

    if (currentSource === 'mysuka' || currentSource === 'sso') {
      window.location.href = 'https://mysuka.web.id';
    } else {
      navigate('/login', { replace: true });
    }
  }, [authSource, logoutLocal, navigate]);

  return (
    <div className="flex flex-col items-center justify-center py-20 text-slate-500 space-y-3 font-sans min-h-[60vh]">
      <Loader2 className="w-8 h-8 animate-spin text-sky-600" />
      <p className="text-sm font-medium text-slate-700">Mengakhiri sesi dan mengalihkan halaman...</p>
    </div>
  );
}