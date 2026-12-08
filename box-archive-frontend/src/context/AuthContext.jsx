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

export const AuthProvider = ({ children }) => {
  const [token, setToken] = useState(() => localStorage.getItem('access_token') || getCookie('access_token'));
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

    document.cookie = 'access_token=; Max-Age=0; path=/;';

    setToken(null);
    setUser(null);
    setAuthSource(null);
  }, []);

  const saveSession = useCallback((accessToken, role, userId, source, userName, sid) => {
    if (accessToken) {
      localStorage.setItem('access_token', accessToken);
      setToken(accessToken);
    }
    if (role) localStorage.setItem('user_role', role);
    if (userId) localStorage.setItem('mysuka_user_id', userId);
    if (source) localStorage.setItem('auth_source', source);
    if (userName) localStorage.setItem('user_name', userName);
    if (sid) localStorage.setItem('portal_sid', sid);

    setAuthSource(source || 'mysuka');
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

        const resolvedUser = {
          id: data.id || data.user_id || profile.sub || profile.identifier,
          mysukaUserId: profile.sub || data.mysuka_user_id || data.id,
          name: profile.name || profile.nama || data.name || 'Pengguna',
          role: (data.role || data.local_role || 'mahasiswa').toLowerCase(),
          email: profile.email || '',
          sid: data.sid || profile.sid || null,
          authSource: data.auth_source || 'mysuka',
        };

        setUser(resolvedUser);
        setAuthSource(resolvedUser.authSource);

        if (extractedToken) {
          saveSession(
            extractedToken,
            resolvedUser.role,
            resolvedUser.id,
            resolvedUser.authSource,
            resolvedUser.name,
            resolvedUser.sid
          );
        }
      } else {
        if (activeToken) {
          const payload = parseJwt(activeToken);
          if (payload && (!payload.exp || payload.exp * 1000 > Date.now())) {
            setUser({
              id: payload.sub,
              mysukaUserId: payload.mysuka_user_id || payload.sub,
              name: payload.name || payload.nama || 'Pengguna',
              role: (payload.role || 'mahasiswa').toLowerCase(),
              email: payload.email || '',
              sid: payload.sid || null,
              authSource: payload.auth_source || 'mysuka',
            });
            setAuthSource(payload.auth_source || 'mysuka');
            setToken(activeToken);
          } else {
            logoutLocal();
          }
        } else {
          setUser(null);
        }
      }
    } catch (err) {
      console.warn("[AuthContext] Verifikasi sesi SSO via /archive/me gagal:", err);
      const fallbackToken = localStorage.getItem('access_token') || getCookie('access_token');
      if (fallbackToken) {
        const payload = parseJwt(fallbackToken);
        if (payload && (!payload.exp || payload.exp * 1000 > Date.now())) {
          setUser({
            id: payload.sub,
            mysukaUserId: payload.mysuka_user_id || payload.sub,
            name: payload.name || payload.nama || 'Pengguna',
            role: (payload.role || 'mahasiswa').toLowerCase(),
            authSource: payload.auth_source || 'mysuka',
          });
          setToken(fallbackToken);
        } else {
          logoutLocal();
        }
      } else {
        setUser(null);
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