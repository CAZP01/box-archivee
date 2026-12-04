import React from 'react';
import { useAuth } from '../context/AuthContext';
import { BookOpen, ArrowLeft, LogOut } from 'lucide-react';

export default function DashboardPage() {
  const { user, authSource, logoutLocal } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <nav className="bg-slate-900 border-b border-slate-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <BookOpen className="w-6 h-6 text-sky-400" />
          <span className="font-bold text-lg">Box Archive</span>
        </div>
        {authSource === 'mysuka' ? (
          <a
            href="https://mysuka.web.id/dashboard"
            className="px-4 py-2 bg-sky-500/10 hover:bg-sky-500/20 text-sky-400 border border-sky-500/30 rounded-xl text-sm font-medium flex items-center gap-2"
          >
            <ArrowLeft className="w-4 h-4" />
            Kembali ke My-SUKA
          </a>
        ) : (
          <button
            onClick={logoutLocal}
            className="px-4 py-2 bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 rounded-xl text-sm font-medium flex items-center gap-2"
          >
            <LogOut className="w-4 h-4" />
            Logout Lokal
          </button>
        )}
      </nav>

      <main className="max-w-5xl mx-auto px-6 py-8">
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 mb-6">
          <h2 className="text-xl font-bold">Dashboard Mahasiswa</h2>
          <p className="text-slate-400 text-sm mt-1">User ID: {user?.id} | Auth: {authSource}</p>
        </div>
      </main>
    </div>
  );
}