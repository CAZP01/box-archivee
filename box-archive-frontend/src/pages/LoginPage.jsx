import React, { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { authService } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { AudioSummaryIllustration } from "../components/ArchiveIllustrations";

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
    <div
      className="min-h-screen flex flex-col justify-center items-center p-4"
      style={{
        backgroundColor: "var(--app-bg)",
        color: "var(--app-text)",
        fontFamily: "var(--app-font)",
      }}
    >
      <div
        className="app-enter app-card-volume max-w-md w-full border p-8"
        style={{
          backgroundColor: "var(--app-surface)",
          borderColor: "var(--app-border)",
          borderRadius: "var(--app-radius-lg)",
        }}
      >
        <div className="text-center mb-8">
          <div className="flex justify-center mb-4">
            <AudioSummaryIllustration />
          </div>
          <h1 className="text-2xl font-bold" style={{ color: "var(--app-text)" }}>
            Box Archive
          </h1>
          <p className="text-sm mt-1 font-medium" style={{ color: "var(--app-text-muted)" }}>
            Rekapan Materi &amp; Transkrip Perkuliahan
          </p>
        </div>

        {error && (
          <div
            className="mb-6 p-3 border-l-4 rounded text-xs"
            style={{
              backgroundColor: "var(--app-danger-soft)",
              borderColor: "var(--app-danger)",
              color: "var(--app-danger)",
            }}
          >
            {error}
          </div>
        )}

        <button
          type="button"
          onClick={handleSSOLogin}
          disabled={loading}
          className="app-btn app-btn-primary w-full min-h-[44px] px-4 font-semibold mb-4 disabled:opacity-50 flex items-center justify-center gap-2 text-sm hover:opacity-95"
          style={{
            backgroundColor: "var(--app-primary)",
            color: "var(--app-on-primary)",
            borderRadius: "var(--app-radius-md)",
          }}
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
                <div className="w-full border-t" style={{ borderColor: "var(--app-border)" }}></div>
              </div>
              <span
                className="relative px-3 text-xs font-semibold"
                style={{
                  backgroundColor: "var(--app-surface)",
                  color: "var(--app-text-muted)",
                }}
              >
                MODE PENGEMBANGAN (BYPASS)
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => handleMockLogin("mahasiswa")}
                disabled={loading}
                className="app-btn app-btn-secondary min-h-[44px] px-3 text-xs font-semibold border transition-opacity disabled:opacity-50 text-center hover:opacity-90"
                style={{
                  backgroundColor: "var(--app-warning-soft)",
                  color: "var(--app-warning)",
                  borderColor: "var(--app-border)",
                  borderRadius: "var(--app-radius-sm)",
                }}
              >
                Login Demo Mahasiswa
              </button>
              <button
                type="button"
                onClick={() => handleMockLogin("dosen")}
                disabled={loading}
                className="app-btn app-btn-secondary min-h-[44px] px-3 text-xs font-semibold border transition-opacity disabled:opacity-50 text-center hover:opacity-90"
                style={{
                  backgroundColor: "var(--app-success-soft)",
                  color: "var(--app-success)",
                  borderColor: "var(--app-border)",
                  borderRadius: "var(--app-radius-sm)",
                }}
              >
                Login Demo Dosen
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
