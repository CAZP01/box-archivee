import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authService } from '../services/api';

const AuthContext = createContext(null);

const getCookie = (name) => {
  if (typeof document === 'undefined') return null;
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return null;
};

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

const applyThemeByAuthSource = (source) => {
  if (typeof document === 'undefined') return;
  if (source === 'mysuka') {
    document.documentElement.dataset.theme = 'mysuka';
  } else {
    delete document.documentElement.dataset.theme;
  }
};

export const AuthProvider = ({ children }) => {
  const [token, setToken] = useState(() => localStorage.getItem('access_token') || getCookie('access_token'));
  const [user, setUser] = useState(null);
  const [authSource, setAuthSource] = useState(() => localStorage.getItem('auth_source') || 'local');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    applyThemeByAuthSource(authSource);
  }, [authSource]);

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

    document.cookie = 'access_token=; Max-Age=0; path=/;';

    applyThemeByAuthSource('local');
    setToken(null);
    setUser(null);
    setAuthSource('local');
  }, []);

  const saveSession = useCallback((accessToken, role, userId, source, userName, sid) => {
    const normalizedSource = source === 'mysuka' ? 'mysuka' : (source || 'local');
    if (accessToken) {
      localStorage.setItem('access_token', accessToken);
      setToken(accessToken);
    }
    if (role) localStorage.setItem('user_role', role);
    if (userId) localStorage.setItem('mysuka_user_id', userId);
    localStorage.setItem('auth_source', normalizedSource);
    if (userName) localStorage.setItem('user_name', userName);
    if (sid) localStorage.setItem('portal_sid', sid);

    applyThemeByAuthSource(normalizedSource);
    setAuthSource(normalizedSource);
    setUser((prev) => ({
      ...(prev || {}),
      id: userId || prev?.id || 'user-local',
      mysukaUserId: userId || prev?.mysukaUserId || 'user-local',
      name: userName || prev?.name || 'Pengguna',
      role: (role || prev?.role || 'mahasiswa').toLowerCase(),
      email: prev?.email || '',
      sid: sid ?? prev?.sid ?? null,
      authSource: normalizedSource,
    }));
  }, []);

  const verifySession = useCallback(async () => {
    setLoading(true);
    try {
      const activeToken = localStorage.getItem('access_token') || getCookie('access_token');

      const res = await fetch('/archive/me', {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...(activeToken ? { 'Authorization': `Bearer ${activeToken}` } : {}),
        },
        credentials: 'include',
      });

      if (res.ok) {
        const data = await res.json();
        const profile = data.profile || {};
        const extractedToken = activeToken || data.access_token || null;
        const resolvedSource = data.auth_source === 'mysuka' ? 'mysuka' : (data.auth_source || 'local');

        const resolvedUser = {
          id: data.id || data.user_id || profile.sub || profile.identifier,
          mysukaUserId: profile.sub || data.mysuka_user_id || data.id,
          name: profile.name || profile.nama || data.name || 'Pengguna',
          role: (data.role || data.local_role || 'mahasiswa').toLowerCase(),
          email: profile.email || '',
          sid: data.sid || profile.sid || null,
          authSource: resolvedSource,
        };

        setUser(resolvedUser);
        setAuthSource(resolvedSource);
        applyThemeByAuthSource(resolvedSource);
        localStorage.setItem('auth_source', resolvedSource);

        if (extractedToken) {
          saveSession(
            extractedToken,
            resolvedUser.role,
            resolvedUser.id,
            resolvedSource,
            resolvedUser.name,
            resolvedUser.sid
          );
        }
      } else if (res.status === 401) {
        // Sesi server dicabut (misal back-channel logout) atau tidak valid
        const storedSource = localStorage.getItem('auth_source');
        if (storedSource === 'mysuka' || !activeToken) {
          logoutLocal();
        } else {
          // Mode local/mock_dev: validasi JWT lokal bila endpoint /archive/me hanya untuk cookie SSO
          const payload = parseJwt(activeToken);
          if (payload && payload.auth_source !== 'mysuka' && (!payload.exp || payload.exp * 1000 > Date.now())) {
            const localSource = payload.auth_source || 'local';
            setUser({
              id: payload.sub,
              mysukaUserId: payload.mysuka_user_id || payload.sub,
              name: payload.name || payload.nama || 'Pengguna',
              role: (payload.role || 'mahasiswa').toLowerCase(),
              email: payload.email || '',
              sid: payload.sid || null,
              authSource: localSource,
            });
            setAuthSource(localSource);
            applyThemeByAuthSource(localSource);
            setToken(activeToken);
          } else {
            logoutLocal();
          }
        }
      } else {
        logoutLocal();
      }
    } catch (err) {
      console.warn("[AuthContext] Verifikasi sesi SSO via /archive/me gagal:", err);
      const fallbackToken = localStorage.getItem('access_token') || getCookie('access_token');
      if (fallbackToken) {
        const payload = parseJwt(fallbackToken);
        if (payload && (!payload.exp || payload.exp * 1000 > Date.now())) {
          const fallbackSource = payload.auth_source === 'mysuka' ? 'mysuka' : (payload.auth_source || 'local');
          setUser({
            id: payload.sub,
            mysukaUserId: payload.mysuka_user_id || payload.sub,
            name: payload.name || payload.nama || 'Pengguna',
            role: (payload.role || 'mahasiswa').toLowerCase(),
            authSource: fallbackSource,
          });
          setAuthSource(fallbackSource);
          applyThemeByAuthSource(fallbackSource);
          setToken(fallbackToken);
        } else {
          logoutLocal();
        }
      } else {
        logoutLocal();
      }
    } finally {
      setLoading(false);
    }
  }, [logoutLocal, saveSession]);

  useEffect(() => {
    verifySession();
  }, [verifySession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        authSource,
        saveSession,
        logoutLocal,
        verifySession,
        loading,
        isAuthenticated: Boolean(user),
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