export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

const getCookie = (name) => {
  if (typeof document === "undefined") return null;
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return null;
};

const getAuthHeaders = (isFormData = false) => {
  const token = localStorage.getItem("access_token") || getCookie("access_token");
  const headers = {};

  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  return headers;
};

export const authService = {
  async getSSOLaunchUrl() {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/launch`, {
        method: "GET",
        headers: {
          "Accept": "application/json",
          "Content-Type": "application/json",
        },
        credentials: "include",
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `HTTP Error ${response.status}`);
      }

      return await response.json();
    } catch (err) {
      console.error("SSO Launch Fetch Error:", err);
      throw new Error("Gagal terhubung ke backend FastAPI. Pastikan server online dan CORS diizinkan.");
    }
  },

  async exchangeCode(code, code_verifier, state) {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/exchange`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ 
        code, 
        code_verifier: code_verifier || "", 
        state: state || "" 
      }),
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const detailMsg = typeof errorData.detail === "string" 
        ? errorData.detail 
        : "Gagal memproses penukaran token otentikasi.";
      throw new Error(detailMsg);
    }

    const data = await response.json();
    
    if (data.access_token) localStorage.setItem("access_token", data.access_token);
    if (data.role) localStorage.setItem("user_role", data.role);
    if (data.mysuka_user_id) localStorage.setItem("mysuka_user_id", data.mysuka_user_id);
    
    const displayName = data.user_name || data.name || data.nama;
    if (displayName) localStorage.setItem("user_name", displayName);
    if (data.auth_source) localStorage.setItem("auth_source", data.auth_source);
    if (data.sid) localStorage.setItem("portal_sid", data.sid);

    return data;
  },

  async mockLogin(role = "mahasiswa", identifier = "2310605001", name = "Aisyah Ayudia Inara") {
    const response = await fetch(`${API_BASE_URL}/api/v1/auth/sso/mock-login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        role,
        identifier,
        name,
        email: `${identifier}@student.uin-suka.ac.id`,
      }),
    });

    if (!response.ok) {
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
    localStorage.setItem("user_name", data.user_name || data.name || name);
    if (data.auth_source) {
      localStorage.setItem("auth_source", data.auth_source);
    }
    
    return data;
  },

  logout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user_role");
    localStorage.removeItem("mysuka_user_id");
    localStorage.removeItem("auth_source");
    localStorage.removeItem("user_name");
    localStorage.removeItem("portal_sid");
    sessionStorage.removeItem("sso_state");
    sessionStorage.removeItem("sso_verifier");
    document.cookie = "access_token=; Max-Age=0; path=/;";
  },

  isAuthenticated() {
    return Boolean(localStorage.getItem("access_token") || getCookie("access_token"));
  },
};

export const courseService = {
  async getMyCourses(tahunAjaran = "2026-2027") {
    const url = `${API_BASE_URL}/api/v1/courses/my-courses?tahun_ajaran=${encodeURIComponent(tahunAjaran)}`;
    
    const response = await fetch(url, {
      method: "GET",
      headers: getAuthHeaders(),
      credentials: "include",
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengambil data mata kuliah.");
    }

    return await response.json();
  },
};

export const meetingService = {
  async getMeetingsBySchedule(idJadwal) {
    const response = await fetch(`${API_BASE_URL}/api/v1/meetings/schedule/${idJadwal}`, {
      method: "GET",
      headers: getAuthHeaders(),
      credentials: "include",
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengambil daftar pertemuan perkuliahan.");
    }

    return await response.json();
  },
};

export const archiveService = {
  async uploadAudio(formData) {
    const response = await fetch(`${API_BASE_URL}/api/v1/archives/process-ephemeral`, {
      method: "POST",
      headers: getAuthHeaders(true),
      credentials: "include",
      body: formData,
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengunggah berkas audio.");
    }

    return await response.json();
  },

  async getStatus(archiveId) {
    const response = await fetch(`${API_BASE_URL}/api/v1/archives/status/${archiveId}`, {
      method: "GET",
      headers: getAuthHeaders(),
      credentials: "include",
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengecek status pemrosesan arsip.");
    }

    return await response.json();
  },

  async getDetail(archiveId) {
    const response = await fetch(`${API_BASE_URL}/api/v1/archives/${archiveId}`, {
      method: "GET",
      headers: getAuthHeaders(),
      credentials: "include",
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Gagal mengambil detail arsip perkuliahan.");
    }

    return await response.json();
  },

  async getByMeeting(idPertemuan) {
    const response = await fetch(`${API_BASE_URL}/api/v1/archives/meeting/${idPertemuan}`, {
      method: "GET",
      headers: getAuthHeaders(),
      credentials: "include",
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || "Belum ada arsip transkrip untuk pertemuan ini.");
    }

    return await response.json();
  },
};