import React from "react";
import { Navigate, Outlet } from "react-router-dom";
import { authService } from "../services/api";

export default function ProtectedRoute({ allowedRoles = [] }) {
  const isAuth = authService.isAuthenticated();
  const userRole = localStorage.getItem("user_role");

  // 1. Jika belum login, alihkan ke halaman login
  if (!isAuth) {
    return <Navigate to="/login" replace />;
  }

  // 2. Jika rute membutuhkan role tertentu dan role user tidak sesuai
  if (allowedRoles.length > 0 && !allowedRoles.includes(userRole)) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4 font-sans">
        <div className="max-w-md w-full bg-white rounded-2xl shadow-lg p-6 text-center border border-slate-100">
          <h2 className="text-xl font-bold text-slate-800 mb-2">Akses Ditolak</h2>
          <p className="text-sm text-slate-500 mb-6">
            Akun Anda ({userRole}) tidak memiliki izin untuk membuka halaman ini.
          </p>
          <button
            onClick={() => window.history.back()}
            className="px-4 py-2 bg-sky-600 hover:bg-sky-700 text-white rounded-lg text-sm font-semibold transition-all"
          >
            Kembali
          </button>
        </div>
      </div>
    );
  }

  // 3. Jika lolos autentikasi & otorisasi, tampilkan rute anak / Outlet
  return <Outlet />;
}