import React, { useEffect, useState, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { authService } from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function SSOCallback() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { saveSession } = useAuth();

  const [statusMessage, setStatusMessage] = useState("Memproses otentikasi My-SUKA SSO...");
  const [error, setError] = useState(null);
  
  // Ref untuk mencegah pencetus ganda (React 18 StrictMode double-mount)
  const isExchangingRef = useRef(false);

  useEffect(() => {
    const processCallback = async () => {
      if (isExchangingRef.current) return;
      isExchangingRef.current = true;

      const code = searchParams.get("code");
      const state = searchParams.get("state");
      const errorParam = searchParams.get("error");
      const errorDescription = searchParams.get("error_description");
      const data = await authService.exchangeCode(code, state);
      saveSession(
        data.access_token, 
        data.role, 
        data.mysuka_user_id, 
        data.auth_source,
        data.name || data.nama
      );

      // 1. Cek jika ada respons eror langsung dari IdP My-SUKA
      if (errorParam) {
        setError(`Otentikasi ditolak: ${errorDescription || errorParam}`);
        return;
      }

      // 2. Validasi kelengkapan parameter callback
      if (!code || !state) {
        setError("Parameter otentikasi tidak lengkap (missing code or state).");
        return;
      }

      // 3. Verifikasi PKCE State dengan nilai simpanan di sessionStorage
      const savedState = sessionStorage.getItem("sso_state");
      if (savedState && savedState !== state) {
        setError("Peringatan Keamanan: State token tidak cocok (CSRF detected).");
        return;
      }

      try {
        setStatusMessage("Menukarkan token otentikasi ke server Box Archive...");
        
        // 4. Kirim code dan state ke Backend FastAPI
        await authService.exchangeCode(code, state);

        // Hapus state sementara setelah sukses
        sessionStorage.removeItem("sso_state");

        setStatusMessage("Login berhasil! Mengalihkan ke dashboard...");
        
        // Redireksi ke dashboard utama
        setTimeout(() => {
          navigate("/archive/dashboard", { replace: true });
        }, 800);

      } catch (err) {
        console.error("SSO Exchange Error:", err);
        setError(err.message || "Gagal melakukan penukaran token otentikasi.");
      }
    };

    processCallback();
  }, [searchParams, navigate]);

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4 font-sans">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-100 p-8 text-center">
        {!error ? (
          <div className="space-y-4">
            <div className="w-16 h-16 bg-sky-50 rounded-full flex items-center justify-center mx-auto">
              <svg
                className="animate-spin h-8 w-8 text-sky-600"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                ></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
            </div>
            <h2 className="text-lg font-bold text-slate-800">Verifikasi Otentikasi</h2>
            <p className="text-sm text-slate-500">{statusMessage}</p>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="w-16 h-16 bg-red-50 rounded-full flex items-center justify-center mx-auto">
              <svg className="w-8 h-8 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
            </div>
            <h2 className="text-lg font-bold text-slate-800">Proses Login Gagal</h2>
            <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 text-left overflow-auto">
              {error}
            </div>
            <button
              onClick={() => navigate("/login", { replace: true })}
              className="w-full py-2.5 bg-slate-800 hover:bg-slate-900 text-white font-semibold rounded-xl text-sm transition-all"
            >
              Kembali ke Halaman Login
            </button>
          </div>
        )}
      </div>
    </div>
  );
}