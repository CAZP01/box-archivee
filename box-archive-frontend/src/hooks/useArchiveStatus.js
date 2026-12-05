import { useState, useEffect } from 'react';

export function useArchiveStatus(archiveId) {
  const [statusData, setStatusData] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!archiveId) return;

    setIsProcessing(true);
    setError(null);

    const checkStatus = async () => {
      try {
        const response = await fetch(`http://localhost:8000/api/v1/archives/status/${archiveId}`);
        if (!response.ok) throw new Error('Gagal mengambil status arsip.');
        
        const data = await response.json();
        setStatusData(data);

        // Hentikan polling jika pemrosesan AI selesai atau gagal
        if (data.status_pemrosesan === 'completed' || data.status_pemrosesan === 'failed') {
          setIsProcessing(false);
        }
      } catch (err) {
        setError(err.message);
        setIsProcessing(false);
      }
    };

    // Panggilan pertama seketika
    checkStatus();

    // Set interval polling setiap 3 detik
    const intervalId = setInterval(() => {
      checkStatus();
    }, 3000);

    return () => clearInterval(intervalId);
  }, [archiveId]);

  return { statusData, isProcessing, error };
}