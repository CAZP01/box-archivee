import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { authService } from '../services/api';

export default function LogoutPage() {
  const navigate = useNavigate();

  useEffect(() => {
    authService.logout();
    navigate('/archive/login', { replace: true });
  }, [navigate]);

  return (
    <div className="flex flex-col items-center justify-center py-20 text-gray-500 space-y-3">
      <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
      <p className="text-sm font-medium">Mengakhiri sesi dan memproses keluar...</p>
    </div>
  );
}