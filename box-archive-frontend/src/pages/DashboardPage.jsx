import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, Loader2, AlertCircle, RefreshCw, User, MapPin, LogIn } from 'lucide-react';
import { courseService } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function DashboardPage({ user: propUser }) {
  const navigate = useNavigate();
  const { user: contextUser } = useAuth();

  const activeUser = propUser || contextUser;

  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchCourses = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await courseService.getMyCourses();
      
      const courseList = Array.isArray(res) 
        ? res 
        : (res?.data || res?.courses || []);
        
      setCourses(courseList);
    } catch (err) {
      console.error("[Dashboard] Error fetching courses:", err);
      setError(err.message || 'Gagal memuat daftar mata kuliah dari backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCourses();
  }, [fetchCourses]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] text-gray-500 space-y-3 font-sans">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
        <p className="text-sm font-medium animate-pulse">Memuat data mata kuliah dari server...</p>
      </div>
    );
  }

  if (error) {
    const isProduction = import.meta.env.PROD || import.meta.env.VITE_ENV === 'production';

    return (
      <div className="bg-red-50 border border-red-200 text-red-800 p-6 rounded-xl space-y-4 max-w-lg mx-auto my-10 font-sans shadow-sm">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
          <span>Gagal Memuat Data Perkuliahan</span>
        </div>
        <p className="text-xs text-red-700 leading-relaxed">{error}</p>
        
        <div className="flex items-center gap-3 pt-1">
          <button
            onClick={fetchCourses}
            className="inline-flex items-center gap-2 text-xs bg-red-600 hover:bg-red-700 text-white font-medium px-4 py-2 rounded-lg transition shadow-sm"
          >
            <RefreshCw size={14} /> Coba Lagi
          </button>
          
          <button
            onClick={() => {
              if (isProduction) {
                window.location.href = '/archive/sso-start';
              } else {
                navigate('/login', { replace: true });
              }
            }}
            className="inline-flex items-center gap-2 text-xs bg-white hover:bg-gray-100 text-gray-700 font-medium px-4 py-2 rounded-lg border border-gray-300 transition shadow-sm"
          >
            <LogIn size={14} /> Login Ulang SSO
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 font-sans max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="flex items-center justify-between border-b border-gray-200 pb-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Daftar Mata Kuliah</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            Sesi perkuliahan aktif untuk <strong className="text-gray-800 font-semibold">{activeUser?.name || activeUser?.nama || 'Pengguna'}</strong>
          </p>
        </div>
        <button
          onClick={fetchCourses}
          className="p-2 text-gray-500 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition"
          title="Refresh Data"
        >
          <RefreshCw size={18} />
        </button>
      </div>

      {courses.length === 0 ? (
        <div className="bg-white p-12 rounded-2xl border border-gray-200 text-center space-y-3 shadow-sm">
          <div className="w-16 h-16 bg-gray-50 rounded-full flex items-center justify-center mx-auto">
            <BookOpen className="w-8 h-8 text-gray-400" />
          </div>
          <h3 className="text-base font-semibold text-gray-800">Tidak Ada Mata Kuliah Aktif</h3>
          <p className="text-xs text-gray-500 max-w-sm mx-auto leading-relaxed">
            Belum ada jadwal perkuliahan yang terdaftar untuk akun ini di database server.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {courses.map((c, index) => {
            const idJadwal = c.jadwal_id || c.id_jadwal || c.id;
            const kodeMk = c.kode_matkul || c.kode_mk || 'INF-MK';
            const namaMatkul = c.nama_matkul || 'Mata Kuliah';
            const dosenNama = c.dosen_nama || 'Dosen Pengampu';
            const ruangKelas = c.ruang || 'Ruang Sesuai Jadwal';
            const infoJadwal = c.hari && c.jam ? `${c.hari}, ${c.jam}` : 'Jadwal Terjadwal';

            return (
              <div
                key={idJadwal || `course-${index}`}
                onClick={() => {
                  if (!idJadwal) {
                    alert("ID Jadwal tidak ditemukan!");
                    return;
                  }
                  navigate(`/course/${idJadwal}`, { state: { courseData: c } });
                }}
                className="bg-white p-5 rounded-xl border border-gray-200 hover:border-blue-500 hover:shadow-md cursor-pointer transition flex flex-col justify-between space-y-4 group"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold px-2.5 py-1 bg-blue-50 text-blue-700 rounded-md group-hover:bg-blue-600 group-hover:text-white transition">
                      {kodeMk} ({c.sks || 3} SKS)
                    </span>
                    {idJadwal && (
                      <span className="text-xs text-gray-400 font-mono">ID: {String(idJadwal).substring(0, 8)}...</span>
                    )}
                  </div>

                  <h3 className="font-bold text-gray-900 text-lg leading-snug group-hover:text-blue-600 transition">
                    {namaMatkul}
                  </h3>

                  <div className="space-y-1.5 text-xs text-gray-600 pt-1">
                    <div className="flex items-center gap-2">
                      <User size={14} className="text-gray-400 shrink-0" />
                      <span className="truncate">{dosenNama}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <MapPin size={14} className="text-gray-400 shrink-0" />
                      <span className="truncate">{ruangKelas}</span>
                    </div>
                  </div>
                </div>

                <div className="pt-3 border-t border-gray-100 flex items-center justify-between text-xs text-gray-500">
                  <span>{infoJadwal}</span>
                  <span className="text-blue-600 font-medium group-hover:translate-x-1 transition-transform inline-block">
                    Lihat Pertemuan &rarr;
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}