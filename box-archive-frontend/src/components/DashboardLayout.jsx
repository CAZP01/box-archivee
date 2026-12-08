import React from 'react';
import { Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LogOut, ExternalLink, BookMarked, User } from 'lucide-react';

export default function DashboardLayout({ children }) {
  const { user, authSource, logoutLocal } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logoutLocal();
    navigate('/login', { replace: true });
  };

  const handleReturnToSuperapp = () => {
    window.location.href = 'https://mysuka.web.id';
  };

  return (
    <div className="min-h-screen bg-slate-50 font-sans flex flex-col">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          
          <div 
            onClick={() => navigate('/dashboard')}
            className="flex items-center gap-3 cursor-pointer group"
          >
            <div className="w-10 h-10 bg-sky-600 rounded-xl flex items-center justify-center text-white font-bold shadow-md shadow-sky-100 group-hover:bg-sky-700 transition">
              <BookMarked size={22} />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-800 leading-tight group-hover:text-sky-600 transition">
                Box Archive
              </h1>
              <p className="text-[10px] text-slate-400 font-medium">My-SUKA Sub-App v1.1.0</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user && (
              <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 bg-slate-100 rounded-lg text-xs">
                <User size={14} className="text-slate-500" />
                <span className="font-semibold text-slate-700">{user.name || user.nama}</span>
                <span className="capitalize px-1.5 py-0.5 bg-sky-100 text-sky-700 font-bold rounded text-[10px]">
                  {user.role}
                </span>
              </div>
            )}

            {authSource === 'mysuka' || authSource === 'sso' ? (
              <button
                onClick={handleReturnToSuperapp}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-sky-600 hover:bg-sky-700 text-white font-semibold text-xs rounded-xl shadow-sm transition"
                title="Kembali ke Portal My-SUKA Superapp"
              >
                <span>Kembali ke My-SUKA</span>
                <ExternalLink size={14} />
              </button>
            ) : (
              <button
                onClick={handleLogout}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-red-50 text-slate-700 hover:text-red-600 font-semibold text-xs rounded-xl border border-slate-200 hover:border-red-200 transition"
                title="Keluar dari Sesi"
              >
                <LogOut size={14} />
                <span>Logout</span>
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {children || <Outlet />}
      </main>
    </div>
  );
}