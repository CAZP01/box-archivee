import { useState, useEffect } from 'react';
import { archiveService } from '../services/api';

export function useArchiveStatus(archiveId) {
  const [statusData, setStatusData] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!archiveId) {
      setIsProcessing(false);
      setStatusData(null);
      return;
    }

    setIsProcessing(true);
    setError(null);

    let intervalId = null;

    const checkStatus = async () => {
      try {
        const data = await archiveService.getStatus(archiveId);
        setStatusData(data);

        const currentStatus = (data?.status_pemrosesan || data?.status || '').toLowerCase();
        const isTerminal = 
          currentStatus === 'completed' || 
          currentStatus === 'selesai' || 
          currentStatus === 'failed' || 
          currentStatus === 'gagal';

        if (isTerminal) {
          setIsProcessing(false);
          if (intervalId) {
            clearInterval(intervalId);
          }
        }
      } catch (err) {
        console.error('[useArchiveStatus] Polling Error:', err);
        setError(err.message || 'Gagal mengecek status pemrosesan arsip.');
        setIsProcessing(false);
        if (intervalId) {
          clearInterval(intervalId);
        }
      }
    };

    checkStatus();

    intervalId = setInterval(() => {
      checkStatus();
    }, 3000);

    return () => {
      if (intervalId) {
        clearInterval(intervalId);
      }
    };
  }, [archiveId]);

  return { statusData, isProcessing, error };
}