import axios from 'axios';

const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL || "https://box-archivee-875j.vercel.app";
export const API_BASE_URL = RAW_BASE_URL.replace(/\/$/, "");

const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }

    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      console.warn("[Axios Interceptor] Sesi tidak valid atau telah kedaluwarsa (401). Membersihkan penyimpanan lokal...");
      
      localStorage.removeItem('access_token');
      localStorage.removeItem('user_role');
      localStorage.removeItem('mysuka_user_id');
      localStorage.removeItem('auth_source');
      localStorage.removeItem('user_name');
      localStorage.removeItem('portal_sid');
    }
    return Promise.reject(error);
  }
);

export default api;