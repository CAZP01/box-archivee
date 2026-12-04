import React, { useState, useEffect } from "react";
import { courseService } from "../services/api";

export default function DashboardPage() {
  const [courses, setCourses] = useState([]);
  const [tahunAjaran, setTahunAjaran] = useState("2026-2027");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Read user role to adjust context labels
  const userRole = localStorage.getItem("user_role") || "mahasiswa";
  const isDosen = userRole.toLowerCase() === "dosen";

  useEffect(() => {
    const loadCourses = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await courseService.getMyCourses(tahunAjaran);
        setCourses(data);
      } catch (err) {
        console.error("Failed to fetch courses:", err);
        setError(err.message || "Gagal memuat daftar mata kuliah.");
      } finally {
        setLoading(false);
      }
    };

    loadCourses();
  }, [tahunAjaran]);

  return (
    <div className="space-y-6">
      {/* Header & Filter Tahun Ajaran */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-800 tracking-tight">
            Daftar Perkuliahan
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {isDosen
              ? "Mata kuliah yang sedang Anda ampu pada semester terpilih."
              : "Mata kuliah aktif yang Anda ikuti pada semester terpilih."}
          </p>
        </div>

        {/* Dropdown Filter Tahun Ajaran */}
        <div className="flex items-center space-x-3 self-start md:self-auto">
          <label htmlFor="tahun-ajaran-select" className="text-xs font-semibold text-slate-500 whitespace-nowrap">
            Tahun Ajaran:
          </label>
          <div className="relative">
            <select
              id="tahun-ajaran-select"
              value={tahunAjaran}
              onChange={(e) => setTahunAjaran(e.target.value)}
              className="bg-slate-50 border border-slate-300 text-slate-800 text-xs font-semibold rounded-xl pl-3 pr-8 py-2 focus:ring-2 focus:ring-sky-500 focus:border-sky-500 outline-none transition-all cursor-pointer appearance-none shadow-sm"
            >
              <option value="2026-2027">2026-2027 (Semester Aktif)</option>
              <option value="2025-2026">2025-2026</option>
              <option value="2024-2025">2024-2025</option>
            </select>
            <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-500">
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content State */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {[1, 2, 3].map((n) => (
            <div key={n} className="bg-white p-5 rounded-2xl border border-slate-200 animate-pulse space-y-4">
              <div className="flex justify-between items-center">
                <div className="h-4 bg-slate-200 rounded w-16"></div>
                <div className="h-4 bg-slate-200 rounded w-12"></div>
              </div>
              <div className="h-6 bg-slate-200 rounded w-3/4"></div>
              <div className="h-4 bg-slate-200 rounded w-1/2"></div>
              <div className="pt-4 border-t border-slate-100 flex justify-between">
                <div className="h-3 bg-slate-200 rounded w-1/3"></div>
                <div className="h-3 bg-slate-200 rounded w-1/4"></div>
              </div>
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="p-6 bg-red-50 border border-red-200 rounded-2xl text-center">
          <p className="text-sm font-semibold text-red-700">{error}</p>
          <button
            onClick={() => setTahunAjaran(tahunAjaran)}
            className="mt-3 px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-xl text-xs font-semibold transition-all shadow-sm"
          >
            Coba Lagi
          </button>
        </div>
      ) : courses.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-3">
          <div className="w-12 h-12 bg-slate-100 rounded-full flex items-center justify-center mx-auto text-slate-400">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
          </div>
          <h3 className="text-base font-bold text-slate-700">Tidak Ada Mata Kuliah</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto">
            Tidak ditemukan jadwal perkuliahan aktif untuk tahun ajaran {tahunAjaran}.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {courses.map((course) => (
            <div
              key={course.jadwal_id}
              className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm hover:shadow-md hover:border-sky-200 transition-all flex flex-col justify-between group"
            >
              <div>
                {/* Header Kartu: Kode & SKS */}
                <div className="flex items-center justify-between mb-3">
                  <span className="text-[11px] font-mono font-semibold px-2.5 py-1 bg-slate-100 group-hover:bg-sky-50 group-hover:text-sky-700 text-slate-600 rounded-lg transition-colors">
                    {course.kode_matkul}
                  </span>
                  <span className="text-xs font-bold text-sky-600 bg-sky-50 px-2 py-0.5 rounded-md">
                    {course.sks} SKS
                  </span>
                </div>

                {/* Nama Mata Kuliah */}
                <h3 className="text-base font-bold text-slate-800 leading-snug group-hover:text-sky-600 transition-colors mb-2">
                  {course.nama_matkul}
                </h3>

                {/* Info Dosen Pengampu */}
                {course.dosen_nama && (
                  <div className="flex items-center space-x-2 text-xs text-slate-500 mb-4">
                    <svg className="w-4 h-4 text-slate-400 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                    </svg>
                    <span className="truncate">{course.dosen_nama}</span>
                  </div>
                )}
              </div>

              {/* Footer Kartu: Waktu & Ruangan */}
              <div className="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                <div className="flex items-center space-x-1.5">
                  <svg className="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>
                    {course.hari}, {course.jam}
                  </span>
                </div>
                <div className="flex items-center space-x-1 font-semibold text-slate-700 bg-slate-50 px-2 py-1 rounded-md">
                  <svg className="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  <span>{course.ruang}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}