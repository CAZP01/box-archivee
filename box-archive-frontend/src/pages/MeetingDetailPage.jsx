// src/pages/MeetingDetailPage.jsx
import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { ArrowLeft, FileText, Sparkles, Loader2, AlertCircle, Clock, BookOpen, Key, CheckSquare } from 'lucide-react';
import { archiveService } from '../services/api';

export default function MeetingDetailPage() {
  const { idPertemuan } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const meeting = location.state?.meetingData || { 
    id_pertemuan: idPertemuan, 
    topik: 'Detail Pertemuan Perkuliahan', 
    pertemuan_ke: 1 
  };
  const course = location.state?.courseData;

  const [archive, setArchive] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('summary');

  useEffect(() => {
    async function fetchArchiveData() {
      if (!idPertemuan) return;
      try {
        setLoading(true);
        setError(null);
        const data = await archiveService.getByMeeting(idPertemuan);
        setArchive(data);
      } catch (err) {
        console.error("[MeetingDetail] Error fetching archive:", err);
        setError(err.message || 'Belum ada arsip transkrip atau ringkasan AI untuk pertemuan ini.');
      } finally {
        setLoading(false);
      }
    }

    fetchArchiveData();
  }, [idPertemuan]);

  const summaryData = archive?.ringkasan || archive?.summary_json || {};
  
  const transcriptSegments = Array.isArray(archive?.segmen_transkrip)
    ? archive.segmen_transkrip
    : Array.isArray(archive?.transcript_segments)
    ? archive.transcript_segments
    : [];

  const fullTextTranscript = typeof archive?.transkrip === 'string'
    ? archive.transkrip
    : archive?.transkrip_teks || archive?.full_text || '';

  return (
    <div className="space-y-6 font-sans">
      <button
        onClick={() => navigate(course?.id_jadwal ? `/course/${course.id_jadwal}` : '/dashboard')}
        className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900 transition font-medium"
      >
        <ArrowLeft size={16} /> Kembali ke {course?.nama_matkul || 'Daftar Pertemuan'}
      </button>

      <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm space-y-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold px-2.5 py-1 bg-blue-50 text-blue-700 rounded-md">
            Pertemuan Ke-{meeting.pertemuan_ke}
          </span>
          {meeting.tanggal_pertemuan && (
            <span className="text-xs text-gray-400">
              • {String(meeting.tanggal_pertemuan).split('T')[0]}
            </span>
          )}
        </div>
        <h2 className="text-2xl font-bold text-gray-900">{meeting.topik || `Materi Pertemuan Ke-${meeting.pertemuan_ke}`}</h2>
        <p className="text-xs text-gray-500 font-mono">ID Sesi: {idPertemuan}</p>
      </div>

      <div className="flex border-b border-gray-200">
        <button
          onClick={() => setActiveTab('summary')}
          className={`px-5 py-3 font-medium text-sm border-b-2 flex items-center gap-2 transition ${
            activeTab === 'summary' 
              ? 'border-blue-600 text-blue-600 font-semibold' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <Sparkles size={16} /> Ringkasan AI
        </button>
        <button
          onClick={() => setActiveTab('transcript')}
          className={`px-5 py-3 font-medium text-sm border-b-2 flex items-center gap-2 transition ${
            activeTab === 'transcript' 
              ? 'border-blue-600 text-blue-600 font-semibold' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <FileText size={16} /> Transkrip Lengkap
        </button>
      </div>

      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 text-gray-500 space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
          <p className="text-sm font-medium">Mengambil hasil analisis Groq & transkrip dari server...</p>
        </div>
      ) : error ? (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 p-6 rounded-xl space-y-2">
          <div className="flex items-center gap-2 font-semibold text-sm text-amber-800">
            <AlertCircle size={18} />
            <span>Arsip Belum Tersedia</span>
          </div>
          <p className="text-xs text-amber-700">{error}</p>
        </div>
      ) : (
        <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
          {activeTab === 'summary' && (
            <div className="space-y-6">
              <div>
                <h3 className="font-bold text-gray-900 text-base mb-2 flex items-center gap-2">
                  <BookOpen size={18} className="text-blue-600" /> Ringkasan Eksekutif
                </h3>
                <p className="text-gray-700 text-sm leading-relaxed bg-gray-50 p-4 rounded-lg border border-gray-100">
                  {summaryData.ringkasan_eksekutif || summaryData.executive_summary || 'Tidak ada ringkasan eksekutif.'}
                </p>
              </div>

              {Array.isArray(summaryData.poin_kunci) && summaryData.poin_kunci.length > 0 && (
                <div>
                  <h3 className="font-bold text-gray-900 text-base mb-3 flex items-center gap-2">
                    <Sparkles size={18} className="text-blue-600" /> Poin-Poin Utama Perkuliahan
                  </h3>
                  <ul className="space-y-2 text-sm text-gray-700">
                    {summaryData.poin_kunci.map((poin, idx) => (
                      <li key={idx} className="flex items-start gap-2 bg-blue-50/50 p-3 rounded-lg border border-blue-50">
                        <span className="text-blue-600 font-bold shrink-0">•</span>
                        <span>{poin}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {Array.isArray(summaryData.istilah_kunci) && summaryData.istilah_kunci.length > 0 && (
                <div>
                  <h3 className="font-bold text-gray-900 text-base mb-3 flex items-center gap-2">
                    <Key size={18} className="text-blue-600" /> Glosarium & Istilah Penting
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {summaryData.istilah_kunci.map((item, idx) => (
                      <div key={idx} className="p-3 bg-gray-50 rounded-lg border border-gray-100 text-xs space-y-1">
                        <strong className="text-blue-700 font-semibold block">{item.istilah || item.term}</strong>
                        <p className="text-gray-600 leading-normal">{item.definisi || item.definition}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {Array.isArray(summaryData.rekomendasi_belajar) && summaryData.rekomendasi_belajar.length > 0 && (
                <div>
                  <h3 className="font-bold text-gray-900 text-base mb-3 flex items-center gap-2">
                    <CheckSquare size={18} className="text-emerald-600" /> Rekomendasi Langkah Belajar
                  </h3>
                  <ul className="space-y-2 text-sm text-gray-700">
                    {summaryData.rekomendasi_belajar.map((langkah, idx) => (
                      <li key={idx} className="flex items-start gap-2 bg-emerald-50/50 p-3 rounded-lg border border-emerald-100">
                        <span className="text-emerald-600 font-bold shrink-0">✓</span>
                        <span>{langkah}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {activeTab === 'transcript' && (
            <div className="space-y-4">
              <h3 className="font-bold text-gray-900 text-base mb-2">Transkrip Suara (Whisper AI)</h3>
              
              {transcriptSegments.length > 0 ? (
                <div className="space-y-2.5 max-h-[550px] overflow-y-auto pr-2">
                  {transcriptSegments.map((seg, idx) => {
                    const startSec = Math.floor(seg.start || 0);
                    const endSec = Math.floor(seg.end || 0);
                    const formatTime = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

                    return (
                      <div key={idx} className="text-xs p-3 bg-gray-50 hover:bg-blue-50/30 rounded-lg border border-gray-100 flex gap-3 transition">
                        <span className="text-blue-600 font-mono font-medium shrink-0 flex items-center gap-1">
                          <Clock size={12} /> [{formatTime(startSec)} - {formatTime(endSec)}]
                        </span>
                        <p className="text-gray-800 leading-relaxed">{seg.text}</p>
                      </div>
                    );
                  })}
                </div>
              ) : fullTextTranscript ? (
                <div className="p-4 bg-gray-50 rounded-lg border border-gray-100 text-sm text-gray-800 whitespace-pre-wrap leading-relaxed">
                  {fullTextTranscript}
                </div>
              ) : (
                <p className="text-xs text-gray-500 py-4">Segmen transkrip tidak ditemukan pada arsip ini.</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}