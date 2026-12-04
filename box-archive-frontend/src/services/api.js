const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "https://box-archive-backend.vercel.app").replace(/\/$/, "");

export const authService = {
  async getSSOLaunchUrl() {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/launch`, {
        method: "GET",
        headers: {
          "Accept": "application/json",
          "Content-Type": "application/json",
        },
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `HTTP Error ${response.status}`);
      }

      return await response.json();
    } catch (err) {
      console.error("SSO Launch Fetch Error:", err);
      throw new Error(
        "Gagal terhubung ke backend FastAPI. Pastikan server online dan CORS diizinkan."
      );
    }
  },
};