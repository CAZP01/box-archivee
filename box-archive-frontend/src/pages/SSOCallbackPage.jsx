import React, { useEffect, useState, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function SSOCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { verifySession, isAuthenticated } = useAuth();

  const [statusMessage, setStatusMessage] = useState("Memverifikasi sesi otentikasi My-SUKA SSO...");
  const [error, setError] = useState(null);

  const isProcessingRef = useRef(false);

  useEffect(() => {
    const handleCallback = async () => {
      if (isProcessingRef.current) return;
      isProcessingRef.current = true;

      const errorParam = searchParams.get("error");
      const errorDescription = searchParams.get("error_description");

      if (errorParam) {
        setError(`Otentikasi ditolak: ${errorDescription || errorParam}`);
        return;
      }

      try {
        setStatusMessage("Sinkronisasi sesi pengguna dengan server Box Archive...");

        await verifySession();

        setStatusMessage("Otentikasi berhasil! Mengalihkan ke dashboard...");

        setTimeout(() => {
          navigate("/dashboard", { replace: true });
        }, 500);
      } catch (err) {
        console.error("[SSO Callback] Sesi gagal diverifikasi:", err);
        setError(err.message || "Gagal mengonfirmasi sesi otentikasi dengan server.");
      }
    };

    handleCallback();
  }, [searchParams, navigate, verifySession]);

  useEffect(() => {
    if (isAuthenticated) {
      navigate("/dashboard", { replace: true });
    }
  }, [isAuthenticated, navigate]);

  return (
    <div
      className="min-h-screen flex flex-col justify-center items-center p-4"
      style={{
        backgroundColor: "var(--app-bg)",
        color: "var(--app-text)",
        fontFamily: "var(--app-font)",
      }}
    >
      <div
        className="max-w-md w-full shadow-xl border p-8 text-center"
        style={{
          backgroundColor: "var(--app-surface)",
          borderColor: "var(--app-border)",
          borderRadius: "var(--app-radius-lg)",
        }}
      >
        {!error ? (
          <div className="space-y-4">
            <div
              className="w-16 h-16 rounded-full flex items-center justify-center mx-auto"
              style={{ backgroundColor: "var(--app-primary-soft)" }}
            >
              <svg
                className="animate-spin h-8 w-8"
                style={{ color: "var(--app-primary)" }}
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
                aria-hidden="true"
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
            <h1 className="text-lg font-bold" style={{ color: "var(--app-text)" }}>
              Verifikasi Otentikasi
            </h1>
            <p className="text-sm" style={{ color: "var(--app-text-muted)" }}>
              {statusMessage}
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            <div
              className="w-16 h-16 rounded-full flex items-center justify-center mx-auto"
              style={{ backgroundColor: "var(--app-danger-soft)" }}
            >
              <svg
                className="w-8 h-8"
                style={{ color: "var(--app-danger)" }}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                aria-hidden="true"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
                />
              </svg>
            </div>
            <h1 className="text-lg font-bold" style={{ color: "var(--app-text)" }}>
              Proses Login Gagal
            </h1>
            <div
              className="p-3 border text-xs text-left overflow-auto"
              style={{
                backgroundColor: "var(--app-danger-soft)",
                borderColor: "var(--app-danger)",
                color: "var(--app-danger)",
                borderRadius: "var(--app-radius-sm)",
              }}
            >
              {error}
            </div>
            <button
              type="button"
              onClick={() => {
                const isProduction = import.meta.env.PROD || import.meta.env.VITE_ENV === "production";
                if (isProduction) {
                  window.location.href = "/archive/sso-start";
                } else {
                  navigate("/login", { replace: true });
                }
              }}
              className="w-full min-h-[44px] font-semibold text-sm transition-opacity hover:opacity-90"
              style={{
                backgroundColor: "var(--app-primary)",
                color: "var(--app-on-primary)",
                borderRadius: "var(--app-radius-md)",
              }}
            >
              Coba Login Kembali
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
