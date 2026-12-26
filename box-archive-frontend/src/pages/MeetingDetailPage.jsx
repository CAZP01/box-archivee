import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  Sparkles,
  Loader2,
  AlertCircle,
  Clock,
  BookOpen,
  Key,
  CheckSquare,
  Copy,
  Check,
} from 'lucide-react';
import { archiveService } from '../services/api';

export default function MeetingDetailPage() {
  const { idPertemuan } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const meeting = location.state?.meetingData || {
    id_pertemuan: idPertemuan,
    topik: 'Detail Pertemuan Perkuliahan',
    pertemuan_ke: 1,
  };
  const course = location.state?.courseData;

  const [archive, setArchive] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('summary');
  const [copiedKey, setCopiedKey] = useState(null);

  useEffect(() => {
    async function fetchArchiveData() {
      if (!idPertemuan) return;
      try {
        setLoading(true);
        setError(null);
        const data = await archiveService.getByMeeting(idPertemuan);
        setArchive(data);
      } catch (err) {
        console.error('[MeetingDetail] Error fetching archive:', err);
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

  const fullTextTranscript =
    typeof archive?.transkrip === 'string'
      ? archive.transkrip
      : archive?.transkrip_teks || archive?.full_text || '';

  const handleCopy = async (key, text) => {
    if (!text || !navigator?.clipboard) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      /* abaikan jika clipboard diblokir */
    }
  };

  return (
    <div className="space-y-6">
      <button
        type="button"
        onClick={() => navigate(course?.id_jadwal || course?.jadwal_id ? `/course/${course.id_jadwal || course.jadwal_id}` : '/dashboard')}
        className="app-btn inline-flex items-center gap-2 text-sm min-h-[44px] px-2 -ml-2 font-medium"
        style={{ color: 'var(--app-text-muted)' }}
      >
        <ArrowLeft size={16} aria-hidden="true" /> Kembali ke {course?.nama_matkul || 'Daftar Pertemuan'}
      </button>

      <div
        className="app-enter app-card-volume p-6 border space-y-2"
        style={{
          backgroundColor: 'var(--app-surface)',
          borderColor: 'var(--app-border)',
          borderRadius: 'var(--app-radius-md)',
        }}
      >
        <div className="flex flex-wrap items-center gap-2">
          <span
            className="text-xs font-semibold px-2.5 py-1 tabular-nums"
            style={{
              backgroundColor: 'var(--app-primary-soft)',
              color: 'var(--app-primary-text-soft)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            Pertemuan Ke-{meeting.pertemuan_ke}
          </span>
          {meeting.tanggal_pertemuan && (
            <span className="text-xs tabular-nums" style={{ color: 'var(--app-text-muted)' }}>
              • {String(meeting.tanggal_pertemuan).split('T')[0]}
            </span>
          )}
        </div>
        <h1 className="text-2xl font-bold leading-snug" style={{ color: 'var(--app-text)' }}>
          {meeting.topik || `Materi Pertemuan Ke-${meeting.pertemuan_ke}`}
        </h1>
        <p className="text-xs font-mono" style={{ color: 'var(--app-text-muted)' }}>
          ID Sesi: {idPertemuan}
        </p>
      </div>

      <div className="flex border-b gap-1 overflow-x-auto" style={{ borderColor: 'var(--app-border)' }} role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'summary'}
          onClick={() => setActiveTab('summary')}
          className="px-4 sm:px-5 min-h-[44px] font-medium text-sm border-b-2 flex items-center gap-2 whitespace-nowrap transition-colors"
          style={{
            borderColor: activeTab === 'summary' ? 'var(--app-primary)' : 'transparent',
            color: activeTab === 'summary' ? 'var(--app-primary)' : 'var(--app-text-muted)',
            fontWeight: activeTab === 'summary' ? 600 : 500,
          }}
        >
          <Sparkles size={16} aria-hidden="true" /> Ringkasan AI
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'transcript'}
          onClick={() => setActiveTab('transcript')}
          className="px-4 sm:px-5 min-h-[44px] font-medium text-sm border-b-2 flex items-center gap-2 whitespace-nowrap transition-colors"
          style={{
            borderColor: activeTab === 'transcript' ? 'var(--app-primary)' : 'transparent',
            color: activeTab === 'transcript' ? 'var(--app-primary)' : 'var(--app-text-muted)',
            fontWeight: activeTab === 'transcript' ? 600 : 500,
          }}
        >
          <FileText size={16} aria-hidden="true" /> Transkrip Lengkap
        </button>
      </div>

      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-3" style={{ color: 'var(--app-text-muted)' }}>
          <Loader2 className="w-8 h-8 animate-spin" style={{ color: 'var(--app-primary)' }} aria-hidden="true" />
          <p className="text-sm font-medium">Mengambil hasil analisis dan transkrip dari server...</p>
        </div>
      ) : error ? (
        <div
          className="app-enter border p-6 space-y-2"
          style={{
            backgroundColor: 'var(--app-warning-soft)',
            borderColor: 'var(--app-warning)',
            color: 'var(--app-warning)',
            borderRadius: 'var(--app-radius-md)',
          }}
        >
          <div className="flex items-center gap-2 font-semibold text-sm">
            <AlertCircle size={18} aria-hidden="true" />
            <span>Arsip Belum Tersedia</span>
          </div>
          <p className="text-xs" style={{ color: 'var(--app-text)' }}>
            {error}
          </p>
        </div>
      ) : (
        <div
          key={activeTab}
          className="app-enter app-card-volume p-6 border"
          style={{
            backgroundColor: 'var(--app-surface)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-md)',
          }}
        >
          {activeTab === 'summary' && (
            <div className="space-y-6">
              <div className="app-stagger" style={{ '--stagger': 0 }}>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <h2 className="font-bold text-base flex items-center gap-2" style={{ color: 'var(--app-text)' }}>
                    <BookOpen size={18} style={{ color: 'var(--app-primary)' }} aria-hidden="true" /> Ringkasan Eksekutif
                  </h2>
                  <button
                    type="button"
                    onClick={() =>
                      handleCopy('summary', summaryData.ringkasan_eksekutif || summaryData.executive_summary || '')
                    }
                    className="app-btn app-btn-secondary inline-flex items-center gap-1.5 px-3 min-h-[36px] text-xs font-medium border"
                    style={{
                      backgroundColor: 'var(--app-surface-muted)',
                      borderColor: 'var(--app-border)',
                      color: 'var(--app-text-muted)',
                      borderRadius: 'var(--app-radius-sm)',
                    }}
                  >
                    {copiedKey === 'summary' ? (
                      <>
                        <Check size={13} style={{ color: 'var(--app-success)' }} aria-hidden="true" /> Tersalin
                      </>
                    ) : (
                      <>
                        <Copy size={13} aria-hidden="true" /> Salin
                      </>
                    )}
                  </button>
                </div>
                <p
                  className="text-sm leading-relaxed p-4 border"
                  style={{
                    backgroundColor: 'var(--app-surface-muted)',
                    borderColor: 'var(--app-border)',
                    color: 'var(--app-text)',
                    borderRadius: 'var(--app-radius-sm)',
                  }}
                >
                  {summaryData.ringkasan_eksekutif || summaryData.executive_summary || 'Tidak ada ringkasan eksekutif.'}
                </p>
              </div>

              {Array.isArray(summaryData.poin_kunci) && summaryData.poin_kunci.length > 0 && (
                <div className="app-stagger" style={{ '--stagger': 1 }}>
                  <h2 className="font-bold text-base mb-3 flex items-center gap-2" style={{ color: 'var(--app-text)' }}>
                    <Sparkles size={18} style={{ color: 'var(--app-primary)' }} aria-hidden="true" /> Poin-Poin Utama Perkuliahan
                  </h2>
                  <ul className="space-y-2 text-sm" style={{ color: 'var(--app-text)' }}>
                    {summaryData.poin_kunci.map((poin, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 p-3 border"
                        style={{
                          backgroundColor: 'var(--app-primary-soft)',
                          borderColor: 'var(--app-border)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        <span className="font-bold shrink-0" style={{ color: 'var(--app-primary)' }}>
                          •
                        </span>
                        <span>{poin}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {Array.isArray(summaryData.istilah_kunci) && summaryData.istilah_kunci.length > 0 && (
                <div className="app-stagger" style={{ '--stagger': 2 }}>
                  <h2 className="font-bold text-base mb-3 flex items-center gap-2" style={{ color: 'var(--app-text)' }}>
                    <Key size={18} style={{ color: 'var(--app-primary)' }} aria-hidden="true" /> Glosarium &amp; Istilah Penting
                  </h2>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {summaryData.istilah_kunci.map((item, idx) => (
                      <div
                        key={idx}
                        className="p-3.5 border text-xs space-y-1"
                        style={{
                          backgroundColor: 'var(--app-surface-muted)',
                          borderColor: 'var(--app-border)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        <strong className="font-semibold block" style={{ color: 'var(--app-primary)' }}>
                          {item.istilah || item.term}
                        </strong>
                        <p className="leading-normal" style={{ color: 'var(--app-text-muted)' }}>
                          {item.definisi || item.definition}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {Array.isArray(summaryData.rekomendasi_belajar) && summaryData.rekomendasi_belajar.length > 0 && (
                <div className="app-stagger" style={{ '--stagger': 3 }}>
                  <h2 className="font-bold text-base mb-3 flex items-center gap-2" style={{ color: 'var(--app-text)' }}>
                    <CheckSquare size={18} style={{ color: 'var(--app-success)' }} aria-hidden="true" /> Rekomendasi Langkah Belajar
                  </h2>
                  <ul className="space-y-2 text-sm" style={{ color: 'var(--app-text)' }}>
                    {summaryData.rekomendasi_belajar.map((langkah, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 p-3 border"
                        style={{
                          backgroundColor: 'var(--app-success-soft)',
                          borderColor: 'var(--app-border)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        <span className="font-bold shrink-0" style={{ color: 'var(--app-success)' }}>
                          ✓
                        </span>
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
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-bold text-base" style={{ color: 'var(--app-text)' }}>
                  Transkrip Suara (Whisper AI)
                </h2>
                {(transcriptSegments.length > 0 || fullTextTranscript) && (
                  <button
                    type="button"
                    onClick={() =>
                      handleCopy(
                        'transcript',
                        transcriptSegments.length > 0
                          ? transcriptSegments.map((s) => s.text).join('\n')
                          : fullTextTranscript
                      )
                    }
                    className="app-btn app-btn-secondary inline-flex items-center gap-1.5 px-3 min-h-[36px] text-xs font-medium border"
                    style={{
                      backgroundColor: 'var(--app-surface-muted)',
                      borderColor: 'var(--app-border)',
                      color: 'var(--app-text-muted)',
                      borderRadius: 'var(--app-radius-sm)',
                    }}
                  >
                    {copiedKey === 'transcript' ? (
                      <>
                        <Check size={13} style={{ color: 'var(--app-success)' }} aria-hidden="true" /> Tersalin
                      </>
                    ) : (
                      <>
                        <Copy size={13} aria-hidden="true" /> Salin Transkrip
                      </>
                    )}
                  </button>
                )}
              </div>

              {transcriptSegments.length > 0 ? (
                <div className="space-y-2.5 max-h-[550px] overflow-y-auto pr-2">
                  {transcriptSegments.map((seg, idx) => {
                    const startSec = Math.floor(seg.start || 0);
                    const endSec = Math.floor(seg.end || 0);
                    const formatTime = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

                    return (
                      <div
                        key={idx}
                        className="app-stagger text-xs p-3.5 border flex flex-col sm:flex-row gap-1.5 sm:gap-3 transition-colors"
                        style={{
                          '--stagger': idx,
                          backgroundColor: 'var(--app-surface-muted)',
                          borderColor: 'var(--app-border)',
                          borderRadius: 'var(--app-radius-sm)',
                        }}
                      >
                        <span
                          className="font-mono font-medium shrink-0 flex items-center gap-1 tabular-nums"
                          style={{ color: 'var(--app-primary)' }}
                        >
                          <Clock size={12} aria-hidden="true" /> [{formatTime(startSec)} - {formatTime(endSec)}]
                        </span>
                        <p className="leading-relaxed" style={{ color: 'var(--app-text)' }}>
                          {seg.text}
                        </p>
                      </div>
                    );
                  })}
                </div>
              ) : fullTextTranscript ? (
                <div
                  className="p-4 border text-sm whitespace-pre-wrap leading-relaxed"
                  style={{
                    backgroundColor: 'var(--app-surface-muted)',
                    borderColor: 'var(--app-border)',
                    color: 'var(--app-text)',
                    borderRadius: 'var(--app-radius-sm)',
                  }}
                >
                  {fullTextTranscript}
                </div>
              ) : (
                <p className="text-xs py-4" style={{ color: 'var(--app-text-muted)' }}>
                  Segmen transkrip tidak ditemukan pada arsip ini.
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
