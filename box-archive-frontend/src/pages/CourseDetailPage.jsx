import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { MessageSquare, Upload, ArrowLeft, Calendar, CheckCircle2, Clock, AlertCircle } from 'lucide-react';
import { meetingService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import LectureAudioUploader from '../components/LectureAudioUploader';
import { ArchiveEmptyIllustration, MeetingWaveIllustration } from '../components/ArchiveIllustrations';

export default function CourseDetailPage({ userRole: propUserRole }) {
  const { idJadwal } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();

  const currentRole = (propUserRole || user?.role || 'mahasiswa').toLowerCase();

  const course = location.state?.courseData || {
    jadwal_id: idJadwal,
    nama_matkul: 'Detail Mata Kuliah',
  };

  const [meetings, setMeetings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showUploadModal, setShowUploadModal] = useState(false);

  const fetchMeetings = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await meetingService.getMeetingsBySchedule(idJadwal);
      setMeetings(data || []);
    } catch (err) {
      console.error('[CourseDetail] Error fetching meetings:', err);
      setError(err.message || 'Gagal mengambil daftar pertemuan perkuliahan.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (idJadwal) {
      fetchMeetings();
    }
  }, [idJadwal]);

  useEffect(() => {
    if (!showUploadModal) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setShowUploadModal(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [showUploadModal]);

  return (
    <div className="space-y-6">
      <button
        type="button"
        onClick={() => navigate('/dashboard')}
        className="app-btn inline-flex items-center gap-2 text-sm min-h-[44px] px-2 -ml-2 font-medium"
        style={{ color: 'var(--app-text-muted)' }}
      >
        <ArrowLeft size={16} aria-hidden="true" /> Kembali ke Daftar Mata Kuliah
      </button>

      {/* Header Mata Kuliah + Banner Aksi */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 app-enter">
        <div
          className="lg:col-span-2 p-6 border app-card-volume space-y-2"
          style={{
            backgroundColor: 'var(--app-surface)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-md)',
          }}
        >
          <span
            className="text-xs font-semibold px-2.5 py-1 inline-block"
            style={{
              backgroundColor: 'var(--app-primary-soft)',
              color: 'var(--app-primary-text-soft)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            {course.kode_matkul || course.kode_mk || 'INF-MK'}
          </span>
          <h1 className="text-2xl font-bold leading-snug" style={{ color: 'var(--app-text)' }}>
            {course.nama_matkul || 'Mata Kuliah'}
          </h1>
          <p className="text-xs" style={{ color: 'var(--app-text-muted)' }}>
            ID Jadwal: <span className="font-mono">{idJadwal}</span>{' '}
            {course.hari && `• ${course.hari}, ${course.jam}`}
          </p>
        </div>

        <div
          className="p-6 border app-card-volume flex flex-col justify-between gap-4"
          style={{
            backgroundColor: 'var(--app-primary-soft)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-md)',
          }}
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="font-semibold text-sm" style={{ color: 'var(--app-text)' }}>
                {currentRole === 'mahasiswa' ? 'Asisten Diskusi Kelas' : 'Pengarsipan Sesi Kelas'}
              </h2>
              <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--app-text-muted)' }}>
                {currentRole === 'mahasiswa'
                  ? 'Tanyakan materi atau klarifikasi poin ringkasan perkuliahan.'
                  : 'Unggah rekaman audio untuk transkrip & ringkasan otomatis.'}
              </p>
            </div>
            <MeetingWaveIllustration className="shrink-0" />
          </div>

          {currentRole === 'mahasiswa' ? (
            /* TODO: Sambungkan ke endpoint chat diskusi AI saat tersedia */
            <button
              type="button"
              disabled
              className="app-btn w-full px-4 min-h-[44px] text-xs font-semibold flex items-center justify-center gap-2 border opacity-75"
              style={{
                backgroundColor: 'var(--app-surface)',
                color: 'var(--app-text-muted)',
                borderColor: 'var(--app-border)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <MessageSquare size={15} aria-hidden="true" /> Tanya AI (Segera Hadir)
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setShowUploadModal(true)}
              className="app-btn app-btn-primary w-full px-4 min-h-[44px] text-xs font-semibold flex items-center justify-center gap-2 hover:opacity-95"
              style={{
                backgroundColor: 'var(--app-primary)',
                color: 'var(--app-on-primary)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <Upload size={15} aria-hidden="true" /> Upload Audio Pertemuan
            </button>
          )}
        </div>
      </div>

      {/* Timeline Daftar Pertemuan */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold" style={{ color: 'var(--app-text)' }}>
            Linimasa Pertemuan
          </h2>
          {!loading && !error && (
            <span className="text-xs font-medium tabular-nums" style={{ color: 'var(--app-text-muted)' }}>
              {meetings.length} Pertemuan
            </span>
          )}
        </div>

        {loading ? (
          <div className="space-y-3" aria-busy="true" aria-label="Memuat daftar pertemuan">
            {[0, 1, 2].map((item) => (
              <div
                key={item}
                className="p-5 border flex items-center gap-4"
                style={{
                  backgroundColor: 'var(--app-surface)',
                  borderColor: 'var(--app-border)',
                  borderRadius: 'var(--app-radius-md)',
                }}
              >
                <div className="w-11 h-11 rounded-lg animate-pulse shrink-0" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
                <div className="flex-1 space-y-2">
                  <div className="h-5 w-2/3 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
                  <div className="h-3.5 w-1/3 rounded animate-pulse" style={{ backgroundColor: 'var(--app-surface-muted)' }} />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div
            className="border p-4 flex items-center gap-2 text-xs"
            style={{
              backgroundColor: 'var(--app-danger-soft)',
              borderColor: 'var(--app-danger)',
              color: 'var(--app-danger)',
              borderRadius: 'var(--app-radius-md)',
            }}
          >
            <AlertCircle size={16} className="shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : meetings.length === 0 ? (
          <div
            className="app-enter p-10 border text-center space-y-3"
            style={{
              backgroundColor: 'var(--app-surface)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-md)',
            }}
          >
            <div className="flex justify-center">
              <ArchiveEmptyIllustration />
            </div>
            <div className="space-y-1">
              <p className="text-sm font-semibold" style={{ color: 'var(--app-text)' }}>
                Belum ada pertemuan perkuliahan
              </p>
              <p className="text-xs" style={{ color: 'var(--app-text-muted)' }}>
                Sesi pertemuan akan muncul setelah dosen mengunggah rekaman audio.
              </p>
            </div>
          </div>
        ) : (
          <div className="relative space-y-3">
            {meetings.map((m, idx) => {
              const idPertemuan = m.id_pertemuan || m.id;
              const statusSelesai =
                m.status?.toLowerCase() === 'selesai' || m.status?.toLowerCase() === 'completed';
              const numLabel = String(m.pertemuan_ke ?? idx + 1).padStart(2, '0');

              return (
                <button
                  type="button"
                  key={idPertemuan}
                  onClick={() =>
                    navigate(`/meeting/${idPertemuan}`, { state: { meetingData: m, courseData: course } })
                  }
                  className="app-stagger app-card-interactive text-left w-full p-4 sm:p-5 border flex flex-col sm:flex-row sm:items-center justify-between gap-4 group"
                  style={{
                    '--stagger': idx,
                    backgroundColor: 'var(--app-surface)',
                    borderColor: 'var(--app-border)',
                    borderRadius: 'var(--app-radius-md)',
                  }}
                >
                  <div className="flex items-start sm:items-center gap-4 min-w-0">
                    <div
                      className="w-11 h-11 flex flex-col items-center justify-center shrink-0 font-bold text-sm tabular-nums"
                      style={{
                        backgroundColor: 'var(--app-primary-soft)',
                        color: 'var(--app-primary-text-soft)',
                        borderRadius: 'var(--app-radius-sm)',
                      }}
                    >
                      {numLabel}
                    </div>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-medium tabular-nums" style={{ color: 'var(--app-text-muted)' }}>
                          Pertemuan Ke-{m.pertemuan_ke}
                        </span>
                        <span
                          className="text-xs font-medium inline-flex items-center gap-1"
                          style={{ color: statusSelesai ? 'var(--app-success)' : 'var(--app-warning)' }}
                        >
                          {statusSelesai ? (
                            <CheckCircle2 size={13} aria-hidden="true" />
                          ) : (
                            <Clock size={13} aria-hidden="true" />
                          )}
                          {m.status || 'Terjadwal'}
                        </span>
                      </div>
                      <h3 className="font-semibold text-base line-clamp-2" style={{ color: 'var(--app-text)' }}>
                        {m.topik || `Materi Pertemuan Ke-${m.pertemuan_ke}`}
                      </h3>
                    </div>
                  </div>

                  <div className="flex items-center justify-between sm:justify-end gap-4 shrink-0 text-xs">
                    <span className="inline-flex items-center gap-1 tabular-nums" style={{ color: 'var(--app-text-muted)' }}>
                      <Calendar size={14} aria-hidden="true" />
                      {m.tanggal_pertemuan ? String(m.tanggal_pertemuan).split('T')[0] : 'Terjadwal'}
                    </span>
                    <span
                      className="font-semibold inline-flex items-center gap-1 transition-transform duration-200 group-hover:translate-x-1.5"
                      style={{ color: 'var(--app-primary)' }}
                    >
                      Buka &rarr;
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {showUploadModal && (
        <div
          className="app-backdrop-in fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50"
          role="dialog"
          aria-modal="true"
          aria-label="Unggah Audio Pertemuan"
        >
          <div
            className="app-modal-in w-full max-w-xl max-h-[90dvh] overflow-y-auto p-5 sm:p-6 relative shadow-xl border"
            style={{
              backgroundColor: 'var(--app-surface)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-lg)',
            }}
          >
            <button
              type="button"
              onClick={() => setShowUploadModal(false)}
              aria-label="Tutup modal unggah audio"
              className="absolute top-3 right-3 min-w-[44px] min-h-[44px] flex items-center justify-center text-lg font-bold rounded-lg"
              style={{ color: 'var(--app-text-muted)' }}
            >
              &times;
            </button>
            <LectureAudioUploader
              schedules={[{ id_jadwal: idJadwal, nama_matkul: course.nama_matkul }]}
              onProcessingComplete={() => {
                setShowUploadModal(false);
                fetchMeetings();
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
