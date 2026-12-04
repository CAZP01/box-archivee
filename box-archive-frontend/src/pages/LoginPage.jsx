import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { LogIn, BookOpen } from 'lucide-react';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showLocal, setShowLocal] = useState(false);
  const [error, setError] = useState('');
  const { saveSession } = useAuth();
  const navigate = useNavigate();

  const handleSSOLogin = async () => {
    try {
      const res = await api.get('/auth/sso/launch');
      window.location.href = res.data.launch_url;
    } catch (err) {
      setError('Gagal terhubung ke Portal SSO My-SUKA.');
    }
  };

  const handleLocalLogin = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post('/auth/login', { email, password });
      saveSession(res.data.access_token, res.data.auth_source);
      navigate('/archive/dashboard');
    } catch (err) {
      setError(err.response?.data?.detail || 'Login gagal.');
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-xl">
        <div className="flex flex-col items-center mb-8">
          <div className="p-3 bg-sky-500/10 rounded-xl mb-3 text-sky-400">
            <BookOpen className="w-10 h-10" />
          </div>
          <h1 className="text-2xl font-bold">Box Archive</h1>
          <p className="text-slate-400 text-sm mt-1">Smartclass & Class Archive System</p>
        </div>

        {error && <div className="mb-4 p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-sm rounded-xl">{error}</div>}

        <button
          onClick={handleSSOLogin}
          className="w-full py-3 bg-sky-400 hover:bg-sky-300 text-slate-950 font-bold rounded-xl transition flex items-center justify-center gap-2"
        >
          <LogIn className="w-5 h-5" />
          Masuk via My-SUKA SSO
        </button>

        <div className="my-6 border-t border-slate-800 relative">
          <span className="absolute left-1/2 -translate-x-1/2 -top-2.5 bg-slate-900 px-2 text-xs text-slate-500 uppercase">atau</span>
        </div>

        {!showLocal ? (
          <button onClick={() => setShowLocal(true)} className="w-full text-center text-sm text-slate-400 hover:text-slate-200">
            Login Khusus Admin / Petugas
          </button>
        ) : (
          <form onSubmit={handleLocalLogin} className="space-y-4">
            <input
              type="email"
              placeholder="Email Operasional"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-4 py-2.5 bg-slate-950 border border-slate-800 rounded-xl text-sm text-slate-100 focus:outline-none focus:border-sky-400"
              required
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2.5 bg-slate-950 border border-slate-800 rounded-xl text-sm text-slate-100 focus:outline-none focus:border-sky-400"
              required
            />
            <button type="submit" className="w-full py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-100 font-medium rounded-xl text-sm">
              Login Lokal
            </button>
          </form>
        )}
      </div>
    </div>
  );
}