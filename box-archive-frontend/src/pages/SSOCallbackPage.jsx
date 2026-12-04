import React, { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

export default function SSOCallbackPage() {
  const [searchParams] = useSearchParams();
  const { saveSession } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const code = searchParams.get('code');
    const state = searchParams.get('state');

    if (code && state) {
      api.post('/auth/sso/exchange', { code, state })
        .then((res) => {
          saveSession(res.data.access_token, res.data.auth_source);
          navigate('/archive/dashboard', { replace: true });
        })
        .catch(() => navigate('/login'));
    }
  }, [searchParams, saveSession, navigate]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center">
      <p className="text-sm text-slate-400 animate-pulse">Memverifikasi Sesi My-SUKA SSO...</p>
    </div>
  );
}