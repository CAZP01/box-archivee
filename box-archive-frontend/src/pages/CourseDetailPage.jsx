import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { MessageSquare, Upload, ArrowLeft, Calendar, CheckCircle2, Clock, Loader2, AlertCircle } from 'lucide-react';
import { meetingService } from '../services/api';
import LectureAudioUploader from '../components/LectureAudioUploader';

export default function CourseDetailPage({ userRole }) {
  const { idJadwal } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const course = location.state?.courseData || { 
    jadwal_id: idJadwal, 
    nama_matkul: 'Detail Mata Kuliah' };
  
  const [meetings, setMeetings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showUploadModal, setShowUploadModal] = useState(false);

  const fetchMeetings = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await meetingService.getMeetingsBySchedule(idJadwal);
      setMeetings(data);
    } catch (err) {
      console.error("[CourseDetail] Error fetching meetings:", err);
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

  return (
    <div className="space-y-6">
      {/* Tombol Navigasi Kembali */}
      <button 
        onClick={() => navigate('/archive')} 
        className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900 transition"
      >
        <ArrowLeft size={16} /> Kembali ke Dashboard
      </button>

      {/* Info Header Mata Kuliah */}
      <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm space-y-1">
        <span className="text-xs font-semibold px-2.5 py-1 bg-blue-50 text-blue-700 rounded-md">
            {course.kode_matkul || course.kode_mk || 'INF-MK'}
        </span>
        <h2 className="text-2xl font-bold text-gray-900 mt-2">{course.nama_matkul || 'Mata Kuliah'}</h2>
        <p className="text-xs text-gray-500">
          ID Jadwal: {idJadwal} {course.hari && `• ${course.hari}, ${course.jam}`}
        </p>
      </div>

      {/* SEGMEN ATAS: BERDASARKAN PERAN (MAHASISWA VS DOSEN) */}
      <div className="bg-blue-50 p-6 rounded-xl border border-blue-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        {userRole === 'mahasiswa' ? (
          <>
            <div>
              <h3 className="font-semibold text-blue-900">Asisten Diskusi Perkuliahan</h3>
              <p className="text-xs text-blue-700 mt-0.5">Tanyakan materi atau klarifikasi poin ringkasan perkuliahan.</p>
            </div>
            <button
              onClick={() => alert('Fitur Chat AI Asisten Diskusi akan segera hadir!')}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium flex items-center justify-center gap-2 shadow-sm transition shrink-0"
            >
              <MessageSquare size={16} /> Tanya AI (Chat)
            </button>
          </>
        ) : (
          <>
            <div>
              <h3 className="font-semibold text-blue-900">Pengarsipan Sesi Kelas</h3>
              <p className="text-xs text-blue-700 mt-0.5">Unggah rekaman audio perkuliahan untuk otomatisasi transkrip & ringkasan AI.</p>
            </div>
            <button
              onClick={() => setShowUploadModal(true)}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-medium flex items-center justify-center gap-2 shadow-sm transition shrink-0"
            >
              <Upload size={16} /> Upload Audio Pertemuan
            </button>
          </>
        )}
      </div>

      {/* SEGMEN BAWAH: DAFTAR PERTEMUAN */}
      <div className="space-y-4">
        <h3 className="text-lg font-bold text-gray-800">Daftar Pertemuan Perkuliahan</h3>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-12 text-gray-500 space-y-2">
            <Loader2 className="w-7 h-7 animate-spin text-blue-600" />
            <p className="text-sm">Memuat daftar pertemuan dari Supabase...</p>
          </div>
        ) : error ? (
          <div className="bg-red-50 border border-red-200 text-red-800 p-4 rounded-xl flex items-center gap-2 text-xs">
            <AlertCircle size={16} className="text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
        ) : meetings.length === 0 ? (
          <div className="bg-white p-8 rounded-xl border border-gray-200 text-center text-gray-500 space-y-1">
            <p className="text-sm font-medium text-gray-700">Belum ada pertemuan perkuliahan</p>
            <p className="text-xs text-gray-400">Sesi pertemuan akan muncul setelah dosen mengunggah rekaman audio.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {meetings.map((m) => {
              const idPertemuan = m.id_pertemuan || m.id;
              const statusSelesai = m.status?.toLowerCase() === 'selesai' || m.status?.toLowerCase() === 'completed';

              return (
                <div
                  key={idPertemuan}
                  onClick={() => navigate(`/archive/meeting/${idPertemuan}`, { state: { meetingData: m, courseData: course } })}
                  className="bg-white p-5 rounded-xl border border-gray-200 hover:border-blue-400 hover:shadow-md cursor-pointer transition space-y-3 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="px-2.5 py-1 bg-gray-100 group-hover:bg-blue-50 group-hover:text-blue-700 text-gray-700 rounded-md text-xs font-semibold transition">
                      Pertemuan Ke-{m.pertemuan_ke}
                    </span>
                    <span className={`text-xs font-medium flex items-center gap-1 ${statusSelesai ? 'text-emerald-600' : 'text-amber-600'}`}>
                      {statusSelesai ? <CheckCircle2 size={14} /> : <Clock size={14} />}
                      {m.status || 'Selesai'}
                    </span>
                  </div>

                  <h4 className="font-semibold text-gray-900 group-hover:text-blue-600 transition line-clamp-2">
                    {m.topik || `Materi Pertemuan Ke-${m.pertemuan_ke}`}
                  </h4>

                  <div className="pt-2 border-t border-gray-100 flex items-center justify-between text-xs text-gray-500">
                    <span className="flex items-center gap-1">
                      <Calendar size={14} /> {m.tanggal_pertemuan || 'Tanggal Terjadwal'}
                    </span>
                    <span className="text-blue-600 font-medium group-hover:translate-x-1 transition-transform inline-block">
                      Buka Transkrip &rarr;
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* MODAL UPLOAD AUDIO UNTUK DOSEN */}
      {showUploadModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl w-full max-w-xl p-6 relative shadow-xl">
            <button
              onClick={() => setShowUploadModal(false)}
              className="absolute top-4 right-4 text-gray-400 hover:text-gray-600 text-xl font-bold"
            >
              ×
            </button>
            <LectureAudioUploader
              schedules={[{ id_jadwal: idJadwal, nama_matkul: course.nama_matkul }]}
              onProcessingComplete={() => {
                setShowUploadModal(false);
                fetchMeetings(); // Refresh list pertemuan setelah upload selesai
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}