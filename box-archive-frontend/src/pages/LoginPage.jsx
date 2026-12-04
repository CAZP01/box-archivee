// import React, { useState } from "react";
// import { authService } from "../services/api";

// export default function LoginPage() {
//   const [loading, setLoading] = useState(false);
//   const [error, setError] = useState(null);

//   const handleSSOLogin = async () => {
//     setLoading(true);
//     setError(null);

//     try {
//       // 1. Minta Launch URL & State dari Backend
//       const { launch_url, state } = await authService.getSSOLaunchUrl();

//       // 2. Simpan state di sessionStorage untuk verifikasi saat callback
//       sessionStorage.setItem("sso_state", state);

//       // 3. Redireksi browser ke Portal SSO My-SUKA
//       window.location.href = launch_url;
//     } catch (err) {
//       setError(err.message || "Terjadi kesalahan saat memulai sesi SSO.");
//       setLoading(false);
//     }
//   };

//   return (
//     <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4 font-sans">
//       <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-100 p-8">
//         {/* Brand Header */}
//         <div className="text-center mb-8">
//           <div className="w-16 h-16 bg-sky-500 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-lg shadow-sky-200">
//             <svg
//               className="w-8 h-8 text-white"
//               fill="none"
//               stroke="currentColor"
//               viewBox="0 0 24 24"
//             >
//               <path
//                 strokeLinecap="round"
//                 strokeLinejoin="round"
//                 strokeWidth={2}
//                 d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"
//               />
//             </svg>
//           </div>
//           <h1 className="text-2xl font-bold text-slate-800 tracking-tight">
//             Box Archive
//           </h1>
//           <p className="text-sm text-slate-500 mt-1">
//             Smartclass & Lecture Archiving Platform
//           </p>
//         </div>

//         {/* Pesan Eror */}
//         {error && (
//           <div className="mb-6 p-4 bg-red-50 border-l-4 border-red-500 rounded text-sm text-red-700">
//             {error}
//           </div>
//         )}

//         {/* Main SSO Login Action */}
//         <div className="space-y-4">
//           <button
//             onClick={handleSSOLogin}
//             disabled={loading}
//             className="w-full py-3.5 px-4 bg-sky-600 hover:bg-sky-700 active:bg-sky-800 text-white font-semibold rounded-xl shadow-md transition-all flex items-center justify-center space-x-3 disabled:opacity-60 disabled:cursor-not-allowed"
//           >
//             {loading ? (
//               <span className="flex items-center space-x-2">
//                 <svg
//                   className="animate-spin h-5 w-5 text-white"
//                   viewBox="0 0 24 24"
//                   fill="none"
//                 >
//                   <circle
//                     className="opacity-25"
//                     cx="12"
//                     cy="12"
//                     r="10"
//                     stroke="currentColor"
//                     strokeWidth="4"
//                   />
//                   <path
//                     className="opacity-75"
//                     fill="currentColor"
//                     d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
//                   />
//                 </svg>
//                 <span>Menghubungkan ke Portal...</span>
//               </span>
//             ) : (
//               <>
//                 <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
//                   <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8z" />
//                 </svg>
//                 <span>Masuk via My-SUKA SSO</span>
//               </>
//             )}
//           </button>
//         </div>

//         {/* Footer Info */}
//         <div className="mt-8 pt-6 border-t border-slate-100 text-center text-xs text-slate-400">
//           Terintegrasi dengan Layanan SSO Institusi My-SUKA v1.1.0
//         </div>
//       </div>
//     </div>
//   );
// }

import React, { useState } from "react";
import { authService } from "../services/api";

export default function LoginPage({ onLoginSuccess }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Alur Login SSO Asli
  const handleSSOLogin = async () => {
    setLoading(true);
    setError(null);
    try {
      const { launch_url, state } = await authService.getSSOLaunchUrl();
      sessionStorage.setItem("sso_state", state);
      window.location.href = launch_url;
    } catch (err) {
      setError(err.message || "Gagal menghubungkan ke server SSO.");
      setLoading(false);
    }
  };

  // Alur Mock Login (Bypass untuk Dev)
  const handleMockLogin = async (role) => {
    setLoading(true);
    setError(null);
    try {
      const identifier = role === "mahasiswa" ? "21106050001" : "198801012020121001";
      const name = role === "mahasiswa" ? "Mahasiswa Test" : "Dosen Test";
      
      await authService.mockLogin(role, identifier, name);
      
      if (onLoginSuccess) {
        onLoginSuccess();
      } else {
        window.location.href = "/dashboard"; // Sesuaikan dengan route dashboard kamu
      }
    } catch (err) {
      setError(err.message || "Gagal melakukan Mock Login.");
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-100 p-8">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-slate-800">Box Archive</h1>
          <p className="text-sm text-slate-500 mt-1">Portal Autentikasi Pengembang</p>
        </div>

        {error && (
          <div className="mb-6 p-3 bg-red-50 border-l-4 border-red-500 rounded text-xs text-red-700">
            {error}
          </div>
        )}

        {/* Tombol Login SSO My-SUKA Asli */}
        <button
          onClick={handleSSOLogin}
          disabled={loading}
          className="w-full py-3 px-4 bg-sky-600 hover:bg-sky-700 text-white font-semibold rounded-xl transition-all mb-4 disabled:opacity-50"
        >
          Masuk via My-SUKA SSO (Production)
        </button>

        {/* Divider Dev Bypass */}
        <div className="relative my-6 text-center">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-slate-200"></div>
          </div>
          <span className="relative bg-white px-3 text-xs font-semibold text-slate-400">
            MODE PENGEMBANGAN (BYPASS)
          </span>
        </div>

        {/* Tombol Bypass Dev */}
        <div className="grid grid-cols-2 gap-3">
          <button
            onClick={() => handleMockLogin("mahasiswa")}
            disabled={loading}
            className="py-2.5 px-3 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-semibold rounded-lg border border-amber-200 transition-all"
          >
            ⚡ Login Demo Mahasiswa
          </button>
          <button
            onClick={() => handleMockLogin("dosen")}
            disabled={loading}
            className="py-2.5 px-3 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-semibold rounded-lg border border-emerald-200 transition-all"
          >
            ⚡ Login Demo Dosen
          </button>
        </div>
      </div>
    </div>
  );
}