import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, RefreshCw, User, MapPin, LogIn, Search, X, Clock } from 'lucide-react';
import { courseService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ArchiveEmptyIllustration, MeetingWaveIllustration } from '../components/ArchiveIllustrations';

export default function DashboardPage({ user: propUser }) {
  const navigate = useNavigate();
  const { user: contextUser } = useAuth();

  const activeUser = propUser || contextUser;

  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [query, setQuery] = useState('');

  const fetchCourses = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await courseService.getMyCourses();

      const courseList = Array.isArray(res)
        ? res
        : res?.data || res?.courses || [];

      setCourses(courseList);
    } catch (err) {
      console.error('[Dashboard] Error fetching courses:', err);
      setError(err.message || 'Gagal memuat daftar mata kuliah dari backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCourses();
  }, [fetchCourses]);

  const filteredCourses = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return courses;
    return courses.filter((c) => {
      const hay = [
        c.nama_matkul,
        c.kode_matkul,
        c.kode_mk,
        c.dosen_nama,
        c.ruang,
        c.hari,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return hay.includes(q);
    });
  }, [courses, query]);

  if (loading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Memuat daftar mata kuliah">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b pb-5" style={{ borderColor: 'var(--app-border)' }}>
          <div className="space-y-2">
            <div className="h-7 w-52 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
            <div className="h-4 w-72 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
          </div>
          <div className="h-11 w-full sm:w-64 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {[0, 1, 2, 3].map((item) => (
            <div
              key={item}
              className={`p-6 border space-y-4 ${item === 0 ? 'lg:col-span-2' : ''}`}
              style={{
                backgroundColor: 'var(--app-surface)',
                borderColor: 'var(--app-border)',
                borderRadius: 'var(--app-radius-md)',
              }}
            >
              <div className="flex justify-between">
                <div className="h-6 w-24 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
                <div className="h-4 w-20 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
              </div>
              <div className="h-6 w-3/4 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
              <div className="space-y-2 pt-1">
                <div className="h-3.5 w-2/3 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
                <div className="h-3.5 w-1/2 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    const isProduction = import.meta.env.PROD || import.meta.env.VITE_ENV === 'production';

    return (
      <div
        className="app-enter border p-6 space-y-4 max-w-lg mx-auto my-10 shadow-sm"
        style={{
          backgroundColor: 'var(--app-danger-soft)',
          borderColor: 'var(--app-danger)',
          color: 'var(--app-danger)',
          borderRadius: 'var(--app-radius-md)',
        }}
      >
        <div className="flex items-center gap-2 font-semibold text-sm">
          <AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>Gagal Memuat Data Perkuliahan</span>
        </div>
        <p className="text-xs leading-relaxed" style={{ color: 'var(--app-text)' }}>
          {error}
        </p>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <button
            type="button"
            onClick={fetchCourses}
            className="app-btn inline-flex items-center gap-2 text-xs font-medium px-4 min-h-[44px] shadow-sm"
            style={{
              backgroundColor: 'var(--app-danger)',
              color: 'var(--app-on-primary)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            <RefreshCw size={14} aria-hidden="true" /> Coba Lagi
          </button>

          <button
            type="button"
            onClick={() => {
              if (isProduction) {
                window.location.href = '/archive/sso-start';
              } else {
                navigate('/login', { replace: true });
              }
            }}
            className="app-btn inline-flex items-center gap-2 text-xs font-medium px-4 min-h-[44px] border shadow-sm"
            style={{
              backgroundColor: 'var(--app-surface)',
              color: 'var(--app-text)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            <LogIn size={14} aria-hidden="true" /> Login Ulang SSO
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header + Pencarian */}
      <div
        className="app-enter app-card-volume p-5 sm:p-6 border flex flex-col lg:flex-row lg:items-center justify-between gap-4"
        style={{
          backgroundColor: 'var(--app-surface)',
          borderColor: 'var(--app-border)',
          borderRadius: 'var(--app-radius-lg)',
        }}
      >
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight" style={{ color: 'var(--app-text)' }}>
              Daftar Mata Kuliah
            </h1>
            <span
              className="text-xs font-semibold px-2.5 py-0.5 tabular-nums"
              style={{
                backgroundColor: 'var(--app-primary-soft)',
                color: 'var(--app-primary-text-soft)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              {courses.length} Kelas
            </span>
          </div>
          <p className="text-sm" style={{ color: 'var(--app-text-muted)' }}>
            Pilih mata kuliah untuk membuka rekapan materi dan transkrip pertemuan{' '}
            <strong className="font-semibold" style={{ color: 'var(--app-text)' }}>
              {activeUser?.name || activeUser?.nama || 'Pengguna'}
            </strong>
          </p>
        </div>

        <div className="flex items-center gap-2 w-full lg:w-auto">
          <div className="relative flex-1 lg:w-72">
            <label htmlFor="search-courses" className="sr-only">
              Cari mata kuliah atau dosen
            </label>
            <Search
              size={16}
              aria-hidden="true"
              className="absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              style={{ color: 'var(--app-text-muted)' }}
            />
            <input
              id="search-courses"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Cari mata kuliah atau dosen..."
              className="w-full min-h-[44px] pl-9 pr-9 text-sm border"
              style={{
                backgroundColor: 'var(--app-surface)',
                borderColor: 'var(--app-border-control)',
                color: 'var(--app-text)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                aria-label="Hapus pencarian"
                className="absolute right-1 top-1/2 -translate-y-1/2 min-w-[36px] min-h-[36px] flex items-center justify-center rounded"
                style={{ color: 'var(--app-text-muted)' }}
              >
                <X size={15} aria-hidden="true" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={fetchCourses}
            aria-label="Muat ulang daftar mata kuliah"
            className="app-btn app-btn-secondary min-w-[44px] min-h-[44px] flex items-center justify-center border shrink-0"
            style={{
              backgroundColor: 'var(--app-surface-muted)',
              color: 'var(--app-text-muted)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-sm)',
            }}
            title="Refresh Data"
          >
            <RefreshCw size={18} aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Konten Utama */}
      {courses.length === 0 ? (
        <div
          className="app-enter p-12 border text-center space-y-4 shadow-sm"
          style={{
            backgroundColor: 'var(--app-surface)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-lg)',
          }}
        >
          <div className="flex justify-center">
            <ArchiveEmptyIllustration />
          </div>
          <div className="space-y-1">
            <h2 className="text-base font-semibold" style={{ color: 'var(--app-text)' }}>
              Tidak Ada Mata Kuliah Aktif
            </h2>
            <p className="text-xs max-w-sm mx-auto leading-relaxed" style={{ color: 'var(--app-text-muted)' }}>
              Belum ada jadwal perkuliahan yang terdaftar untuk akun ini di database server.
            </p>
          </div>
        </div>
      ) : filteredCourses.length === 0 ? (
        <div
          className="app-enter p-10 border text-center space-y-3"
          style={{
            backgroundColor: 'var(--app-surface)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-md)',
          }}
        >
          <p className="text-sm font-semibold" style={{ color: 'var(--app-text)' }}>
            Tidak ada mata kuliah yang cocok dengan "{query}"
          </p>
          <button
            type="button"
            onClick={() => setQuery('')}
            className="app-btn px-4 min-h-[44px] text-xs font-semibold border"
            style={{
              backgroundColor: 'var(--app-primary-soft)',
              color: 'var(--app-primary-text-soft)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            Tampilkan Semua Kelas
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {filteredCourses.map((c, index) => {
            const idJadwal = c.jadwal_id || c.id_jadwal || c.id;
            const kodeMk = c.kode_matkul || c.kode_mk || 'INF-MK';
            const namaMatkul = c.nama_matkul || 'Mata Kuliah';
            const dosenNama = c.dosen_nama || 'Dosen Pengampu';
            const ruangKelas = c.ruang || 'Ruang Sesuai Jadwal';
            const infoJadwal = c.hari && c.jam ? `${c.hari}, ${c.jam}` : 'Jadwal Terjadwal';
            const isFeatured = index === 0 && !query.trim() && filteredCourses.length > 2;

            return (
              <button
                type="button"
                key={idJadwal || `course-${index}`}
                onClick={() => {
                  if (!idJadwal) return;
                  navigate(`/course/${idJadwal}`, { state: { courseData: c } });
                }}
                className={`app-stagger app-card-interactive text-left w-full p-6 border flex flex-col justify-between gap-5 group ${
                  isFeatured ? 'lg:col-span-2' : ''
                }`}
                style={{
                  '--stagger': index,
                  backgroundColor: isFeatured
                    ? 'color-mix(in srgb, var(--app-primary-soft) 32%, var(--app-surface))'
                    : 'var(--app-surface)',
                  borderColor: 'var(--app-border)',
                  borderRadius: 'var(--app-radius-md)',
                }}
              >
                <div className="flex items-start justify-between gap-4 w-full">
                  <div className="space-y-3 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className="text-xs font-semibold px-2.5 py-1 tabular-nums"
                        style={{
                          backgroundColor: 'var(--app-primary-soft)',
                          color: 'var(--app-primary-text-soft)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        {kodeMk} • {c.sks || 3} SKS
                      </span>
                      <span
                        className="text-xs px-2 py-1 inline-flex items-center gap-1 tabular-nums"
                        style={{
                          backgroundColor: 'var(--app-surface-muted)',
                          color: 'var(--app-text-muted)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        <Clock size={12} aria-hidden="true" />
                        {infoJadwal}
                      </span>
                    </div>

                    <h2
                      className={`font-bold leading-snug ${isFeatured ? 'text-xl' : 'text-lg'}`}
                      style={{ color: 'var(--app-text)' }}
                    >
                      {namaMatkul}
                    </h2>
                  </div>

                  {isFeatured && <MeetingWaveIllustration className="hidden sm:block shrink-0" />}
                </div>

                <div className="space-y-3 w-full">
                  <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs" style={{ color: 'var(--app-text-muted)' }}>
                    <span className="inline-flex items-center gap-1.5">
                      <User size={14} className="shrink-0" aria-hidden="true" />
                      <span className="truncate">{dosenNama}</span>
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin size={14} className="shrink-0" aria-hidden="true" />
                      <span className="truncate">{ruangKelas}</span>
                    </span>
                  </div>

                  <div
                    className="pt-3 border-t w-full flex items-center justify-between text-xs"
                    style={{
                      borderColor: 'var(--app-border)',
                      color: 'var(--app-text-muted)',
                    }}
                  >
                    <span className="font-mono tabular-nums">
                      {idJadwal ? `ID: ${String(idJadwal).substring(0, 10)}` : 'Kelas Aktif'}
                    </span>
                    <span
                      className="font-semibold inline-flex items-center gap-1 transition-transform duration-200 group-hover:translate-x-1.5"
                      style={{ color: 'var(--app-primary)' }}
                    >
                      Buka Arsip Pertemuan &rarr;
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
