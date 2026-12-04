import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import SSOCallback from "./pages/SSOCallbackPage";
import ProtectedRoute from "./components/ProtectedRoute";
import DashboardLayout from "./components/DashboardLayout";

// Contoh Halaman Dalam
function OverviewPage() {
  const role = localStorage.getItem("user_role");
  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <h1 className="text-xl font-bold text-slate-800">Selamat Datang di Box Archive</h1>
        <p className="text-xs text-slate-500 mt-1">
          Sistem otomatisasi rekaman kuliah & pencatatan ringkasan berbasis AI.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <span className="text-xs text-slate-400 font-semibold block mb-1">Status Sesi</span>
          <span className="text-sm font-bold text-emerald-600">Terautentikasi ({role})</span>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/archive/sso-callback" element={<SSOCallback />} />

        {/* Rute Terproteksi Berlay-out Dashboard */}
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route path="/archive/dashboard" element={<OverviewPage />} />
            {/* Tambahkan rute internal lain di sini */}
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/archive/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
}