// src/components/LectureAudioUploader.jsx
import React, { useState } from 'react';
import { UploadCloud, CheckCircle2, AlertCircle, Loader2, FileAudio } from 'lucide-react';
import { useArchiveStatus } from '../hooks/useArchiveStatus';
import { API_BASE_URL } from '../services/api';

export default function LectureAudioUploader({ schedules = [], onProcessingComplete }) {
  const [selectedJadwal, setSelectedJadwal] = useState('');
  const [topik, setTopik] = useState('');
  const [file, setFile] = useState(null);

  const [uploading, setUploading] = useState(false);
  const [archiveId, setArchiveId] = useState(null);
  const [uploadError, setUploadError] = useState(null);

  // Custom Hook Polling Status Transkripsi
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
      const token = localStorage.getItem('access_token');
      
      // Menggunakan API_BASE_URL terpusat & Auth Header
      const response = await fetch(`${API_BASE_URL}/api/v1/archives/process-ephemeral`, {
        method: 'POST',
        headers: token ? { 'Authorization': `Bearer ${token}` } : {},
        body: formData
      });

      if (!response.ok) {
        const errorDetail = await response.json().catch(() => ({}));
        throw new Error(errorDetail.detail || errorDetail.message || 'Gagal mengunggah berkas audio.');
      }

      const result = await response.json();
      const newArchiveId = result.id_arsip || result.id_pertemuan || result.id;
      setArchiveId(newArchiveId);
    } catch (err) {
      console.error('[AudioUploader] Error:', err);
      setUploadError(err.message || 'Terjadi kesalahan saat mengunggah audio.');
    } finally {
      setUploading(false);
    }
  };

  // Normalisasi Nilai Status dari Backend
  const currentStatus = (statusData?.status_pemrosesan || statusData?.status || '').toLowerCase();
  const isCompleted = currentStatus === 'completed' || currentStatus === 'selesai';
  const isFailed = currentStatus === 'failed' || currentStatus === 'gagal';
  const isStillProcessing = currentStatus === 'pending' || currentStatus === 'processing' || isProcessing;

  // Callback ke Parent Component saat Pemrosesan Selesai
  React.useEffect(() => {
    if (isCompleted && onProcessingComplete && archiveId) {
      onProcessingComplete(archiveId);
    }
  }, [isCompleted, archiveId, onProcessingComplete]);

  return (
    <div className="max-w-2xl mx-auto p-6 bg-white rounded-xl shadow-md border border-gray-100">
      <h2 className="text-xl font-bold text-gray-800 mb-4">Pengarsipan Audio Perkuliahan</h2>

      {/* STAGE 1: FORM INPUT & UPLOAD */}
      {!archiveId && (
        <form onSubmit={handleSubmit} className="space-y-4">
          {uploadError && (
            <div className="p-3 text-sm text-red-700 bg-red-50 rounded-lg flex items-center gap-2">
              <AlertCircle size={18} className="shrink-0" />
              <span>{uploadError}</span>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Jadwal Kuliah</label>
            <select
              value={selectedJadwal}
              onChange={(e) => setSelectedJadwal(e.target.value)}
              className="w-full p-2.5 bg-gray-50 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none text-gray-800 text-sm"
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
            <label className="block text-sm font-medium text-gray-700 mb-1">Topik Pertemuan</label>
            <input
              type="text"
              placeholder="Contoh: Implementasi SSO RS256 & Microservices"
              value={topik}
              onChange={(e) => setTopik(e.target.value)}
              className="w-full p-2.5 bg-gray-50 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none text-gray-800 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Berkas Audio Perkuliahan (.mp3 / .m4a / .wav)
            </label>
            <div className="relative border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-blue-500 transition-colors">
              <input
                type="file"
                accept="audio/*"
                onChange={handleFileChange}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              />
              <div className="flex flex-col items-center justify-center space-y-2">
                <UploadCloud className="w-10 h-10 text-gray-400" />
                {file ? (
                  <p className="text-sm font-medium text-blue-600 flex items-center gap-1">
                    <FileAudio size={16} /> {file.name}
                  </p>
                ) : (
                  <p className="text-sm text-gray-500">Klik atau seret file audio ke area ini</p>
                )}
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={uploading}
            className="w-full py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg shadow transition duration-200 flex items-center justify-center gap-2 disabled:opacity-50 text-sm"
          >
            {uploading ? (
              <>
                <Loader2 className="animate-spin" size={18} />
                <span>Mengirim Audio...</span>
              </>
            ) : (
              <span>Mulai Arsipkan (One-Click Upload)</span>
            )}
          </button>
        </form>
      )}

      {/* STAGE 2: STATUS INDIKATOR & REAL-TIME POLLING */}
      {archiveId && (
        <div className="py-8 text-center space-y-4">
          {isStillProcessing && !isFailed ? (
            <div className="flex flex-col items-center space-y-3">
              <Loader2 className="w-12 h-12 text-blue-600 animate-spin" />
              <h3 className="text-lg font-semibold text-gray-800">Pemrosesan AI Sedang Berjalan...</h3>
              <p className="text-sm text-gray-500 max-w-md">
                Groq Whisper sedang mentranskripsikan audio dan model LLM mengekstrak poin penting serta ringkasan perkuliahan.
              </p>
              <div className="inline-flex items-center gap-2 px-3 py-1 bg-blue-50 text-blue-700 rounded-full text-xs font-medium">
                Pertemuan Ke-{statusData?.pertemuan_ke || 1} • Status: {currentStatus || 'Processing'}
              </div>
            </div>
          ) : isCompleted ? (
            <div className="flex flex-col items-center space-y-3">
              <CheckCircle2 className="w-12 h-12 text-emerald-500" />
              <h3 className="text-lg font-bold text-gray-800">Pengarsipan Berhasil Selesai!</h3>
              <p className="text-sm text-gray-600">
                Transkrip dan ringkasan AI telah tersimpan di basis data Supabase.
              </p>
              <button
                onClick={() => {
                  setArchiveId(null);
                  setFile(null);
                  setTopik('');
                }}
                className="mt-2 px-4 py-2 bg-gray-100 hover:bg-gray-200 text-gray-700 font-medium rounded-lg text-sm transition"
              >
                Unggah Audio Lain
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center space-y-3">
              <AlertCircle className="w-12 h-12 text-red-500" />
              <h3 className="text-lg font-semibold text-gray-800">Gagal Memproses Audio</h3>
              <p className="text-sm text-red-600 max-w-md">
                {pollingError || statusData?.error_log || 'Terjadi kesalahan pada pipeline AI server.'}
              </p>
              <button
                onClick={() => {
                  setArchiveId(null);
                  setUploading(false);
                }}
                className="px-4 py-2 bg-red-50 hover:bg-red-100 text-red-700 font-medium rounded-lg text-sm transition"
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