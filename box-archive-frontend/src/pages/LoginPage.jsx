import React, { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { authService } from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function LoginPage({ onLoginSuccess }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const navigate = useNavigate();
  const location = useLocation();
  const { saveSession } = useAuth();

  const isProduction = import.meta.env.PROD || import.meta.env.VITE_ENV === "production";

  const fromPath = location.state?.from?.pathname || "/dashboard";

  const handleSSOLogin = () => {
    setLoading(true);
    setError(null);

    sessionStorage.removeItem("sso_state");
    sessionStorage.removeItem("sso_verifier");

    const returnPath = encodeURIComponent(fromPath);
    window.location.href = `https://mysuka.web.id/archive/sso-start?next=${returnPath}`;
  };

  const handleMockLogin = async (role) => {
    setLoading(true);
    setError(null);
    try {
      const identifier = role === "mahasiswa" ? "2310605001" : "192005";
      const name = role === "mahasiswa" ? "Aisyah Ayudia Inara" : "Fitri Wulandari";
      
      const data = await authService.mockLogin(role, identifier, name);
      
      saveSession(
        data.access_token, 
        data.role, 
        data.mysuka_user_id, 
        data.auth_source || "mock_dev",
        data.user_name || data.name || name,
        data.sid || null
      );

      if (onLoginSuccess) {
        onLoginSuccess();
      }
    
      navigate(fromPath, { replace: true });
    } catch (err) {
      console.error("[Mock Login] Error:", err);
      setError(err.message || "Gagal melakukan Mock Login. Pastikan Anda berada di lingkungan pengembangan lokal.");
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4 font-sans">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-100 p-8">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-slate-800">Box Archive</h1>
          <p className="text-sm text-slate-500 mt-1 font-medium">Portal Autentikasi Superapp SSO</p>
        </div>

        {error && (
          <div className="mb-6 p-3 bg-red-50 border-l-4 border-red-500 rounded text-xs text-red-700">
            {error}
          </div>
        )}

        <button
          onClick={handleSSOLogin}
          disabled={loading}
          className="w-full py-3 px-4 bg-sky-600 hover:bg-sky-700 text-white font-semibold rounded-xl transition-all mb-4 disabled:opacity-50 shadow-sm flex items-center justify-center gap-2 text-sm"
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <span className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></span>
              Mengalihkan ke My-SUKA SSO...
            </span>
          ) : (
            "Masuk via My-SUKA SSO"
          )}
        </button>

        {!isProduction && (
          <>
            <div className="relative my-6 text-center">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-slate-200"></div>
              </div>
              <span className="relative bg-white px-3 text-xs font-semibold text-slate-400">
                MODE PENGEMBANGAN (BYPASS)
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => handleMockLogin("mahasiswa")}
                disabled={loading}
                className="py-2.5 px-3 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-semibold rounded-lg border border-amber-200 transition-all disabled:opacity-50 text-center"
              >
                ⚡ Login Demo Mahasiswa
              </button>
              <button
                onClick={() => handleMockLogin("dosen")}
                disabled={loading}
                className="py-2.5 px-3 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-semibold rounded-lg border border-emerald-200 transition-all disabled:opacity-50 text-center"
              >
                ⚡ Login Demo Dosen
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}