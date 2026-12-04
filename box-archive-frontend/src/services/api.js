const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "https://box-archive-backend.vercel.app";

export const authService = {
  /**
   * Mengambil Launch URL dan PKCE State dari Backend
   */
  async getSSOLaunchUrl() {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/launch`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    });

    if (!response.ok) {
      throw new Error("Gagal menghubungkan ke server autentikasi.");
    }

    return await response.json();
  },
};