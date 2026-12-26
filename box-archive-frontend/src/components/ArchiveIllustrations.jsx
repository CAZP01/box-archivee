import React from 'react';

/**
 * Ilustrasi kotak arsip & dokumen kuliah (untuk empty state mata kuliah / pertemuan).
 * Menggunakan variabel CSS --app-* agar otomatis mengikuti tema local maupun My-SUKA.
 */
export function ArchiveEmptyIllustration({ className = '' }) {
  return (
    <svg
      width="128"
      height="96"
      viewBox="0 0 128 96"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={className}
    >
      {/* Dokumen di dalam kotak arsip */}
      <rect
        x="34"
        y="14"
        width="60"
        height="46"
        rx="6"
        fill="var(--app-surface)"
        stroke="var(--app-border-control)"
        strokeWidth="2"
      />
      <line x1="44" y1="26" x2="78" y2="26" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="44" y1="35" x2="84" y2="35" stroke="var(--app-border-control)" strokeWidth="2" strokeLinecap="round" />
      <line x1="44" y1="43" x2="68" y2="43" stroke="var(--app-border-control)" strokeWidth="2" strokeLinecap="round" />

      {/* Badan kotak arsip */}
      <path
        d="M22 44C22 40.6863 24.6863 38 28 38H46L52 45H76L82 38H100C103.314 38 106 40.6863 106 44V76C106 79.3137 103.314 82 100 82H28C24.6863 82 22 79.3137 22 76V44Z"
        fill="var(--app-primary-soft)"
        stroke="var(--app-primary)"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      {/* Pegangan kotak arsip */}
      <rect
        x="52"
        y="56"
        width="24"
        height="6"
        rx="3"
        fill="var(--app-surface)"
        stroke="var(--app-primary)"
        strokeWidth="1.75"
      />
    </svg>
  );
}

/**
 * Ilustrasi alur rekaman audio kelas menjadi catatan terstruktur (untuk LoginPage).
 */
export function AudioSummaryIllustration({ className = '' }) {
  return (
    <svg
      width="104"
      height="68"
      viewBox="0 0 104 68"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={className}
    >
      {/* Kartu latar lembut */}
      <rect
        x="4"
        y="6"
        width="96"
        height="56"
        rx="12"
        fill="var(--app-primary-soft)"
        stroke="var(--app-border)"
        strokeWidth="1.5"
      />
      {/* Gelombang suara kelas */}
      <line x1="20" y1="28" x2="20" y2="40" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="26" y1="21" x2="26" y2="47" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="32" y1="25" x2="32" y2="43" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="38" y1="30" x2="38" y2="38" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />

      {/* Konektor transformasi */}
      <path
        d="M46 34H56M53 30.5L56.5 34L53 37.5"
        stroke="var(--app-text-muted)"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Lembar ringkasan arsip */}
      <rect
        x="62"
        y="16"
        width="26"
        height="36"
        rx="5"
        fill="var(--app-surface)"
        stroke="var(--app-primary)"
        strokeWidth="1.75"
      />
      <line x1="68" y1="25" x2="82" y2="25" stroke="var(--app-primary)" strokeWidth="2" strokeLinecap="round" />
      <line x1="68" y1="32" x2="80" y2="32" stroke="var(--app-border-control)" strokeWidth="1.75" strokeLinecap="round" />
      <line x1="68" y1="38" x2="77" y2="38" stroke="var(--app-border-control)" strokeWidth="1.75" strokeLinecap="round" />
      <circle cx="82" cy="44" r="3" fill="var(--app-secondary)" />
    </svg>
  );
}

/**
 * Ilustrasi ringkas gelombang audio & arsip pertemuan (untuk banner CourseDetailPage).
 */
export function MeetingWaveIllustration({ className = '' }) {
  return (
    <svg
      width="56"
      height="44"
      viewBox="0 0 56 44"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={className}
    >
      <rect
        x="2"
        y="2"
        width="52"
        height="40"
        rx="10"
        fill="var(--app-surface)"
        stroke="var(--app-border)"
        strokeWidth="1.5"
      />
      <line x1="15" y1="18" x2="15" y2="26" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="21" y1="13" x2="21" y2="31" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="27" y1="16" x2="27" y2="28" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="33" y1="11" x2="33" y2="33" stroke="var(--app-secondary)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1="39" y1="17" x2="39" y2="27" stroke="var(--app-primary)" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}
