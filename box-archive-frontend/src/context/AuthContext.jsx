// src/context/AuthContext.jsx
import React, { createContext, useContext, useState, useEffect } from 'react';
import { authService } from '../services/api';

const AuthContext = createContext(null);

const parseJwt = (token) => {
  try {
    const base64Url = token.split('.')[1];
    if (!base64Url) return null;
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    return JSON.parse(jsonPayload);
  } catch (e) {
    console.error("Gagal mendekode JWT:", e);
    return null;
  }
};

export const AuthProvider = ({ children }) => {
  const [token, setToken] = useState(() => localStorage.getItem('access_token'));
  const [user, setUser] = useState(null);
  const [authSource, setAuthSource] = useState(() => localStorage.getItem('auth_source'));
  const [loading, setLoading] = useState(true);

  const updateUserFromToken = (currentToken) => {
    if (!currentToken) {
      setUser(null);
      setAuthSource(null);
      return;
    }

    const payload = parseJwt(currentToken);
    const storedRole = localStorage.getItem('user_role');
    const storedUserId = localStorage.getItem('mysuka_user_id');
    const storedUserName = localStorage.getItem('user_name');

    if (payload) {
      setUser({
        id: payload.sub || payload.mysuka_user_id || storedUserId,
        name: payload.name || payload.nama || storedUserName || 'Pengguna',
        role: payload.role || payload.user_role || storedRole || 'mahasiswa',
        email: payload.email || '',
      });
      setAuthSource(payload.auth_source || localStorage.getItem('auth_source') || 'sso');
    } else {
      logoutLocal();
    }
  };

  useEffect(() => {
    updateUserFromToken(token);
    setLoading(false);
  }, [token]);

  const saveSession = (accessToken, role, userId, source, userName) => {
    localStorage.setItem('access_token', accessToken);
    if (role) localStorage.setItem('user_role', role);
    if (userId) localStorage.setItem('mysuka_user_id', userId);
    if (source) localStorage.setItem('auth_source', source);
    if (userName) localStorage.setItem('user_name', userName);

    setToken(accessToken);
    setAuthSource(source || localStorage.getItem('auth_source'));
    updateUserFromToken(accessToken);
  };

  const logoutLocal = () => {
    authService.logout();
    setToken(null);
    setUser(null);
    setAuthSource(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        authSource,
        saveSession,
        logoutLocal,
        loading,
        isAuthenticated: Boolean(token),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth harus digunakan di dalam AuthProvider');
  }
  return context;
};