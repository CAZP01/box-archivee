import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authService } from '../services/api';

const AuthContext = createContext(null);

const parseJwt = (token) => {
  try {
    if (!token || typeof token !== 'string') return null;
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

  const logoutLocal = useCallback(() => {
    try {
      if (authService && typeof authService.logout === 'function') {
        authService.logout();
      }
    } catch (err) {
      console.warn("Eror saat memanggil authService.logout:", err);
    }

    localStorage.removeItem('access_token');
    localStorage.removeItem('user_role');
    localStorage.removeItem('mysuka_user_id');
    localStorage.removeItem('auth_source');
    localStorage.removeItem('user_name');
    localStorage.removeItem('portal_sid');

    setToken(null);
    setUser(null);
    setAuthSource(null);
  }, []);

  const updateUserFromToken = useCallback((currentToken) => {
    if (!currentToken) {
      setUser(null);
      setAuthSource(null);
      return;
    }

    const payload = parseJwt(currentToken);

    if (payload && payload.exp && payload.exp * 1000 < Date.now()) {
      console.warn("Sesi lokal telah kedaluwarsa.");
      logoutLocal();
      return;
    }

    const storedRole = localStorage.getItem('user_role');
    const storedUserId = localStorage.getItem('mysuka_user_id');
    const storedUserName = localStorage.getItem('user_name');
    const storedSource = localStorage.getItem('auth_source');
    const storedSid = localStorage.getItem('portal_sid');

    if (payload) {
      const extractedSource = payload.auth_source || storedSource || 'mysuka';
      
      setUser({
        id: payload.sub || storedUserId,
        mysukaUserId: payload.mysuka_user_id || storedUserId || payload.sub,
        name: payload.name || payload.nama || storedUserName || 'Pengguna',
        role: (payload.role || storedRole || 'mahasiswa').toLowerCase(),
        email: payload.email || '',
        sid: payload.sid || storedSid || null,
        authSource: extractedSource,
      });

      setAuthSource(extractedSource);
    } else {
      logoutLocal();
    }
  }, [logoutLocal]);

  useEffect(() => {
    updateUserFromToken(token);
    setLoading(false);
  }, [token, updateUserFromToken]);

  const saveSession = (accessToken, role, userId, source, userName, sid) => {
    if (accessToken) localStorage.setItem('access_token', accessToken);
    if (role) localStorage.setItem('user_role', role);
    if (userId) localStorage.setItem('mysuka_user_id', userId);
    if (source) localStorage.setItem('auth_source', source);
    if (userName) localStorage.setItem('user_name', userName);
    if (sid) localStorage.setItem('portal_sid', sid);

    setToken(accessToken);
    updateUserFromToken(accessToken);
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
        isAuthenticated: Boolean(token && user),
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