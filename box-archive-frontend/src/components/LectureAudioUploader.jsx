import React, { useState, useEffect } from 'react';
import { UploadCloud, CheckCircle2, AlertCircle, Loader2, FileAudio } from 'lucide-react';
import { useArchiveStatus } from '../hooks/useArchiveStatus';
import { archiveService } from '../services/api';

export default function LectureAudioUploader({ schedules = [], onProcessingComplete }) {
  const [selectedJadwal, setSelectedJadwal] = useState('');
  const [topik, setTopik] = useState('');
  const [file, setFile] = useState(null);

  const [uploading, setUploading] = useState(false);
  const [archiveId, setArchiveId] = useState(null);
  const [uploadError, setUploadError] = useState(null);

  const { statusData, isProcessing, error: pollingError } = useArchiveStatus(archiveId);

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedJadwal || !topik || !file) {
      setUploadError('Harap lengkapi jadwal, topik, dan berkas audio.');
      return;
    }

    setUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('id_jadwal', selectedJadwal);
    formData.append('topik', topik);
    formData.append('file', file);

    try {
      const result = await archiveService.uploadAudio(formData);
      const newArchiveId = result.id_arsip || result.id_pertemuan || result.id;
      setArchiveId(newArchiveId);
    } catch (err) {
      console.error('[AudioUploader] Error:', err);
      setUploadError(err.message || 'Terjadi kesalahan saat mengunggah audio.');
    } finally {
      setUploading(false);
    }
  };

  const currentStatus = (statusData?.status_pemrosesan || statusData?.status || '').toLowerCase();
  const isCompleted = currentStatus === 'completed' || currentStatus === 'selesai';
  const isFailed = currentStatus === 'failed' || currentStatus === 'gagal' || Boolean(statusData?.error_log);

  const isStillProcessing = !isFailed && !isCompleted && (currentStatus === 'pending' || currentStatus === 'processing' || isProcessing);

  useEffect(() => {
    if (isCompleted && onProcessingComplete && archiveId) {
      onProcessingComplete(archiveId);
    }
  }, [isCompleted, archiveId, onProcessingComplete]);

  return (
    <div
      className="max-w-2xl mx-auto p-6"
      style={{
        backgroundColor: 'var(--app-surface)',
        borderRadius: 'var(--app-radius-md)',
      }}
    >
      <h2 className="text-xl font-bold mb-4" style={{ color: 'var(--app-text)' }}>
        Pengarsipan Audio Perkuliahan
      </h2>

      {/* STAGE 1: FORM INPUT & UPLOAD */}
      {!archiveId && (
        <form onSubmit={handleSubmit} className="space-y-4">
          {uploadError && (
            <div
              className="p-3 text-sm flex items-center gap-2 border"
              style={{
                backgroundColor: 'var(--app-danger-soft)',
                borderColor: 'var(--app-danger)',
                color: 'var(--app-danger)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <AlertCircle size={18} className="shrink-0" aria-hidden="true" />
              <span>{uploadError}</span>
            </div>
          )}

          <div>
            <label htmlFor="upload-jadwal" className="block text-sm font-medium mb-1" style={{ color: 'var(--app-text)' }}>
              Jadwal Kuliah
            </label>
            <select
              id="upload-jadwal"
              value={selectedJadwal}
              onChange={(e) => setSelectedJadwal(e.target.value)}
              className="w-full p-2.5 border text-sm"
              style={{
                backgroundColor: 'var(--app-surface-muted)',
                borderColor: 'var(--app-border-control)',
                color: 'var(--app-text)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <option value="">-- Pilih Jadwal Perkuliahan --</option>
              {schedules.map((s, idx) => {
                const idJadwalVal = s.jadwal_id || s.id_jadwal || s.id;
                return (
                  <option key={idJadwalVal || idx} value={idJadwalVal}>
                    {s.nama_matkul} {s.hari && s.jam ? `(${s.hari}, ${s.jam})` : ''}
                  </option>
                );
              })}
            </select>
          </div>

          <div>
            <label htmlFor="upload-topik" className="block text-sm font-medium mb-1" style={{ color: 'var(--app-text)' }}>
              Topik Pertemuan
            </label>
            <input
              id="upload-topik"
              type="text"
              placeholder="Contoh: Implementasi SSO RS256 & Microservices"
              value={topik}
              onChange={(e) => setTopik(e.target.value)}
              className="w-full p-2.5 border text-sm"
              style={{
                backgroundColor: 'var(--app-surface-muted)',
                borderColor: 'var(--app-border-control)',
                color: 'var(--app-text)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            />
          </div>

          <div>
            <label htmlFor="upload-audio-file" className="block text-sm font-medium mb-1" style={{ color: 'var(--app-text)' }}>
              Berkas Audio Perkuliahan (.mp3 / .m4a / .wav)
            </label>
            <div
              className="relative border-2 border-dashed p-6 text-center transition-colors"
              style={{
                borderColor: 'var(--app-border-control)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <input
                id="upload-audio-file"
                type="file"
                accept="audio/*"
                onChange={handleFileChange}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              />
              <div className="flex flex-col items-center justify-center space-y-2">
                <UploadCloud className="w-10 h-10" style={{ color: 'var(--app-text-muted)' }} aria-hidden="true" />
                {file ? (
                  <p className="text-sm font-medium flex items-center gap-1" style={{ color: 'var(--app-primary)' }}>
                    <FileAudio size={16} aria-hidden="true" /> {file.name}
                  </p>
                ) : (
                  <p className="text-sm" style={{ color: 'var(--app-text-muted)' }}>
                    Klik atau seret file audio ke area ini
                  </p>
                )}
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={uploading}
            className="app-btn w-full min-h-[44px] font-semibold shadow flex items-center justify-center gap-2 disabled:opacity-50 text-sm hover:opacity-90"
            style={{
              backgroundColor: 'var(--app-primary)',
              color: 'var(--app-on-primary)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            {uploading ? (
              <>
                <Loader2 className="animate-spin" size={18} aria-hidden="true" />
                <span>Mengirim Audio...</span>
              </>
            ) : (
              <span>Mulai Arsipkan (One-Click Upload)</span>
            )}
          </button>
        </form>
      )}

      {archiveId && (
        <div className="py-8 text-center space-y-4">
          {isStillProcessing ? (
            <div className="flex flex-col items-center space-y-3">
              <Loader2 className="w-12 h-12 animate-spin" style={{ color: 'var(--app-info)' }} aria-hidden="true" />
              <h3 className="text-lg font-semibold" style={{ color: 'var(--app-text)' }}>
                Pemrosesan AI Sedang Berjalan...
              </h3>
              <p className="text-sm max-w-md" style={{ color: 'var(--app-text-muted)' }}>
                Groq Whisper sedang mentranskripsikan audio dan model LLM mengekstrak poin penting serta ringkasan perkuliahan.
              </p>
              <div
                className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium"
                style={{
                  backgroundColor: 'var(--app-primary-soft)',
                  color: 'var(--app-primary-text-soft)',
                }}
              >
                Pertemuan Ke-{statusData?.pertemuan_ke || 1} • Status: {currentStatus || 'Processing'}
              </div>
            </div>
          ) : isCompleted ? (
            <div className="flex flex-col items-center space-y-3">
              <CheckCircle2 className="w-12 h-12" style={{ color: 'var(--app-success)' }} aria-hidden="true" />
              <h3 className="text-lg font-bold" style={{ color: 'var(--app-text)' }}>
                Pengarsipan Berhasil Selesai!
              </h3>
              <p className="text-sm" style={{ color: 'var(--app-text-muted)' }}>
                Transkrip dan ringkasan AI telah tersimpan di basis data Supabase.
              </p>
              <button
                type="button"
                onClick={() => {
                  setArchiveId(null);
                  setFile(null);
                  setTopik('');
                }}
                className="app-btn app-btn-secondary mt-2 px-4 min-h-[44px] font-medium border text-sm"
                style={{
                  backgroundColor: 'var(--app-surface-muted)',
                  borderColor: 'var(--app-border)',
                  color: 'var(--app-text)',
                  borderRadius: 'var(--app-radius-sm)',
                }}
              >
                Unggah Audio Lain
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center space-y-3">
              <AlertCircle className="w-12 h-12" style={{ color: 'var(--app-danger)' }} aria-hidden="true" />
              <h3 className="text-lg font-semibold" style={{ color: 'var(--app-text)' }}>
                Gagal Memproses Audio
              </h3>
              <p className="text-sm max-w-md" style={{ color: 'var(--app-danger)' }}>
                {pollingError || statusData?.error_log || 'Terjadi kesalahan pada pipeline AI server.'}
              </p>
              <button
                type="button"
                onClick={() => {
                  setArchiveId(null);
                  setUploading(false);
                }}
                className="app-btn px-4 min-h-[44px] font-medium border text-sm"
                style={{
                  backgroundColor: 'var(--app-danger-soft)',
                  borderColor: 'var(--app-danger)',
                  color: 'var(--app-danger)',
                  borderRadius: 'var(--app-radius-sm)',
                }}
              >
                Coba Unggah Ulang
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}