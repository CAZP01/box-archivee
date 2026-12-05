const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "https://box-archivee-875j.vercel.app").replace(/\/$/, "");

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

    async exchangeCode(code, state) {
        const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/exchange`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ code, state }),
        });

        if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const detailMsg = typeof errorData.detail === "string" 
            ? errorData.detail 
            : "Gagal memproses penukaran token otentikasi.";
        throw new Error(detailMsg);
        }

        const data = await response.json();

        // Simpan credential lokal ke localStorage
        localStorage.setItem("access_token", data.access_token);
        localStorage.setItem("user_role", data.role);
        localStorage.setItem("mysuka_user_id", data.mysuka_user_id);
        if (data.auth_source) localStorage.setItem("auth_source", data.auth_source);

        return data;
    },

  async mockLogin(role = "mahasiswa", identifier = "2310605001", name = "Aisyah Ayudia Inara") {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/mock-login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        role,
        identifier,
        name,
        email: `${identifier}@student.uin-suka.ac.id`,
      }),
    });

    if (!response.ok) {
      // Ambil detail error dari FastAPI backend
      const errorData = await response.json().catch(() => ({}));
      const detailMsg = typeof errorData.detail === "string" 
        ? errorData.detail 
        : JSON.stringify(errorData.detail || "HTTP Error " + response.status);
      
      throw new Error(`Mock Login Gagal: ${detailMsg}`);
    }

    const data = await response.json();
    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("user_role", data.role);
    localStorage.setItem("mysuka_user_id", data.mysuka_user_id);
    
    return data;
  },

    logout() {
        localStorage.removeItem("access_token");
        localStorage.removeItem("user_role");
        localStorage.removeItem("mysuka_user_id");
        localStorage.removeItem("auth_source");
        sessionStorage.removeItem("sso_state");
    },

    isAuthenticated() {
        return Boolean(localStorage.getItem("access_token"));
    },
};

export const courseService = {
  async getMyCourses(tahunAjaran = "2026-2027") {
    const token = localStorage.getItem("access_token");
    
    // Kirim query parameter ?tahun_ajaran=2026
    const url = `${API_BASE_URL}/api/v1/courses/my-courses?tahun_ajaran=${encodeURIComponent(tahunAjaran)}`;
    
    const response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengambil data mata kuliah.");
    }

    return await response.json();
  },
};