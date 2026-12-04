import React, { createContext, useContext, useState, useEffect } from 'react';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('access_token'));
  const [authSource, setAuthSource] = useState(localStorage.getItem('auth_source'));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (token) {
      try {
        const payload = JSON.parse(atob(token.split('.')[1]));
        setUser({ id: payload.sub, role: payload.role });
        setAuthSource(payload.auth_source);
      } catch (err) {
        logoutLocal();
      }
    }
    setLoading(false);
  }, [token]);

  const saveSession = (accessToken, source) => {
    localStorage.setItem('access_token', accessToken);
    localStorage.setItem('auth_source', source);
    setToken(accessToken);
    setAuthSource(source);
  };

  const logoutLocal = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('auth_source');
    setToken(null);
    setUser(null);
    setAuthSource(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, authSource, saveSession, logoutLocal, loading }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);