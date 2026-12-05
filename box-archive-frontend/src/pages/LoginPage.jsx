import React, { useState } from "react";
import { authService } from "../services/api";

export default function LoginPage({ onLoginSuccess }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Alur Login SSO Asli
  const handleSSOLogin = async () => {
    setLoading(true);
    setError(null);
    try {
      const { launch_url, state } = await authService.getSSOLaunchUrl();
      sessionStorage.setItem("sso_state", state);
      window.location.href = launch_url;
    } catch (err) {
      setError(err.message || "Gagal menghubungkan ke server SSO.");
      setLoading(false);
    }
  };

  // Alur Mock Login (Bypass untuk Dev)
  const handleMockLogin = async (role) => {
    setLoading(true);
    setError(null);
    try {
      const identifier = role === "mahasiswa" ? "2310605001" : "192005";
      const name = role === "mahasiswa" ? "Aisyah Ayudia Inara" : "Fitri Wulandari";
      
      await authService.mockLogin(role, identifier, name);
      
      if (onLoginSuccess) {
        onLoginSuccess();
      } else {
        window.location.href = "/dashboard"; // Sesuaikan dengan route dashboard kamu
      }
    } catch (err) {
      setError(err.message || "Gagal melakukan Mock Login.");
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-100 p-8">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-slate-800">Box Archive</h1>
          <p className="text-sm text-slate-500 mt-1">Portal Autentikasi Pengembang</p>
        </div>

        {error && (
          <div className="mb-6 p-3 bg-red-50 border-l-4 border-red-500 rounded text-xs text-red-700">
            {error}
          </div>
        )}

        {/* Tombol Login SSO My-SUKA Asli */}
        <button
          onClick={handleSSOLogin}
          disabled={loading}
          className="w-full py-3 px-4 bg-sky-600 hover:bg-sky-700 text-white font-semibold rounded-xl transition-all mb-4 disabled:opacity-50"
        >
          Masuk via My-SUKA SSO (Production)
        </button>

        {/* Divider Dev Bypass */}
        <div className="relative my-6 text-center">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-slate-200"></div>
          </div>
          <span className="relative bg-white px-3 text-xs font-semibold text-slate-400">
            MODE PENGEMBANGAN (BYPASS)
          </span>
        </div>

        {/* Tombol Bypass Dev */}
        <div className="grid grid-cols-2 gap-3">
          <button
            onClick={() => handleMockLogin("mahasiswa")}
            disabled={loading}
            className="py-2.5 px-3 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-semibold rounded-lg border border-amber-200 transition-all"
          >
            ⚡ Login Demo Mahasiswa
          </button>
          <button
            onClick={() => handleMockLogin("dosen")}
            disabled={loading}
            className="py-2.5 px-3 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-semibold rounded-lg border border-emerald-200 transition-all"
          >
            ⚡ Login Demo Dosen
          </button>
        </div>
      </div>
    </div>
  );
}