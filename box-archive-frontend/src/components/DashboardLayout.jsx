import React, { useState, useEffect, useRef } from 'react';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { courseService } from '../services/api';
import {
  LogOut,
  BookMarked,
  LayoutGrid,
  BookOpen,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  X,
  ArrowLeft,
} from 'lucide-react';

function getInitials(name) {
  if (!name) return 'BA';
  const parts = String(name).trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[1][0]).toUpperCase();
}

export default function DashboardLayout({ children }) {
  const { user, authSource, logoutLocal } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCourses, setSidebarCourses] = useState([]);
  const mobileTriggerRef = useRef(null);

  const isMySuka = authSource === 'mysuka';

  useEffect(() => {
    let active = true;
    courseService
      .getMyCourses()
      .then((res) => {
        if (!active) return;
        const list = Array.isArray(res) ? res : res?.data || res?.courses || [];
        setSidebarCourses(list.slice(0, 6));
      })
      .catch(() => {
        if (active) setSidebarCourses([]);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
        mobileTriggerRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  const handleLogout = () => {
    logoutLocal();
    navigate('/login', { replace: true });
  };

  const isDashboardActive = location.pathname === '/dashboard' || location.pathname === '/';
  const displayName = user?.name || user?.nama || 'Pengguna';
  const displayRole = user?.role || 'mahasiswa';

  const renderNavContent = (isCompact) => (
    <div className="flex flex-col h-full">
      {/* Brand + Collapse */}
      <div
        className={`flex items-center ${isCompact ? 'justify-center px-2' : 'justify-between px-4'} h-16 border-b shrink-0`}
        style={{ borderColor: 'var(--app-border)' }}
      >
        {!isCompact && (
          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            className="flex items-center gap-2.5 text-left min-h-[44px] rounded-lg pr-2"
          >
            <div
              className="w-9 h-9 flex items-center justify-center shrink-0 shadow-sm"
              style={{
                backgroundColor: 'var(--app-primary)',
                color: 'var(--app-on-primary)',
                borderRadius: 'var(--app-radius-sm)',
              }}
            >
              <BookMarked size={18} aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <span className="block text-sm font-bold truncate" style={{ color: 'var(--app-text)' }}>
                Box Archive
              </span>
              <span className="block text-xs truncate" style={{ color: 'var(--app-text-muted)' }}>
                Arsip Perkuliahan
              </span>
            </div>
          </button>
        )}

        <button
          type="button"
          onClick={() => setCollapsed((v) => !v)}
          aria-expanded={!collapsed}
          aria-label={collapsed ? 'Perluas bilah navigasi' : 'Ciutkan bilah navigasi'}
          className="hidden md:inline-flex items-center justify-center min-w-[44px] min-h-[44px] rounded-lg app-btn"
          style={{ color: 'var(--app-text-muted)' }}
          title={collapsed ? 'Perluas sidebar' : 'Ciutkan sidebar'}
        >
          {collapsed ? <PanelLeftOpen size={18} aria-hidden="true" /> : <PanelLeftClose size={18} aria-hidden="true" />}
        </button>

        {mobileOpen && (
          <button
            type="button"
            onClick={() => {
              setMobileOpen(false);
              mobileTriggerRef.current?.focus();
            }}
            aria-label="Tutup menu navigasi"
            className="md:hidden inline-flex items-center justify-center min-w-[44px] min-h-[44px] rounded-lg"
            style={{ color: 'var(--app-text-muted)' }}
          >
            <X size={20} aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Menu Utama */}
      <nav aria-label="Menu utama Box Archive" className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        <div className="space-y-1">
          {!isCompact && (
            <p className="px-3 text-xs font-semibold tracking-wider uppercase" style={{ color: 'var(--app-text-muted)' }}>
              Navigasi
            </p>
          )}
          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            aria-label="Daftar Mata Kuliah"
            aria-current={isDashboardActive ? 'page' : undefined}
            className={`w-full flex items-center ${isCompact ? 'justify-center px-2' : 'gap-3 px-3'} min-h-[44px] text-sm transition-colors relative`}
            style={{
              backgroundColor: isDashboardActive ? 'var(--app-primary-soft)' : 'transparent',
              color: isDashboardActive ? 'var(--app-primary-text-soft)' : 'var(--app-text)',
              fontWeight: isDashboardActive ? 600 : 500,
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            {isDashboardActive && (
              <span
                aria-hidden="true"
                className="absolute left-0 top-2 bottom-2 w-1 rounded-r"
                style={{ backgroundColor: 'var(--app-primary)' }}
              />
            )}
            <LayoutGrid size={18} className="shrink-0" aria-hidden="true" />
            {!isCompact && <span className="truncate">Mata Kuliah</span>}
          </button>
        </div>

        {/* Pintasan Mata Kuliah */}
        {sidebarCourses.length > 0 && (
          <div className="space-y-1">
            {!isCompact && (
              <p className="px-3 text-xs font-semibold tracking-wider uppercase" style={{ color: 'var(--app-text-muted)' }}>
                Kelas Aktif
              </p>
            )}
            {sidebarCourses.map((c, idx) => {
              const idJadwal = c.jadwal_id || c.id_jadwal || c.id;
              if (!idJadwal) return null;
              const isCurrent = location.pathname === `/course/${idJadwal}`;
              const label = c.nama_matkul || c.kode_matkul || `Kelas ${idx + 1}`;

              return (
                <button
                  type="button"
                  key={idJadwal}
                  onClick={() => navigate(`/course/${idJadwal}`, { state: { courseData: c } })}
                  aria-label={label}
                  aria-current={isCurrent ? 'page' : undefined}
                  title={isCompact ? label : undefined}
                  className={`w-full flex items-center ${isCompact ? 'justify-center px-2' : 'gap-3 px-3'} min-h-[44px] text-xs transition-colors relative`}
                  style={{
                    backgroundColor: isCurrent ? 'var(--app-primary-soft)' : 'transparent',
                    color: isCurrent ? 'var(--app-primary-text-soft)' : 'var(--app-text-muted)',
                    fontWeight: isCurrent ? 600 : 500,
                    borderRadius: 'var(--app-radius-sm)',
                  }}
                >
                  {isCurrent && (
                    <span
                      aria-hidden="true"
                      className="absolute left-0 top-2 bottom-2 w-1 rounded-r"
                      style={{ backgroundColor: 'var(--app-primary)' }}
                    />
                  )}
                  <BookOpen size={16} className="shrink-0" aria-hidden="true" />
                  {!isCompact && <span className="truncate text-left">{label}</span>}
                </button>
              );
            })}
          </div>
        )}
      </nav>

      {/* Identitas Pengguna + Logout */}
      <div className="p-3 border-t space-y-2 shrink-0" style={{ borderColor: 'var(--app-border)' }}>
        <div
          className={`flex items-center ${isCompact ? 'justify-center' : 'gap-2.5 px-2'} py-1.5`}
          title={isCompact ? `${displayName} (${displayRole})` : undefined}
        >
          <div
            className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold shrink-0 border-2"
            style={{
              backgroundColor: 'var(--app-primary-soft)',
              color: 'var(--app-primary-text-soft)',
              borderColor: 'var(--app-secondary)',
            }}
          >
            {getInitials(displayName)}
          </div>
          {!isCompact && (
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold truncate" style={{ color: 'var(--app-text)' }}>
                {displayName}
              </p>
              <p className="text-xs capitalize truncate" style={{ color: 'var(--app-text-muted)' }}>
                {displayRole}
              </p>
            </div>
          )}
        </div>

        {isMySuka && (
          <a
            href="https://mysuka.web.id"
            aria-label="Kembali ke Portal My-SUKA"
            title={isCompact ? 'Kembali ke My-SUKA' : undefined}
            className={`app-btn app-btn-secondary w-full flex items-center ${isCompact ? 'justify-center px-2' : 'gap-2.5 px-3'} min-h-[44px] text-xs font-semibold border`}
            style={{
              backgroundColor: 'var(--app-primary-soft)',
              color: 'var(--app-primary-text-soft)',
              borderColor: 'var(--app-border)',
              borderRadius: 'var(--app-radius-sm)',
            }}
          >
            <ArrowLeft size={15} className="shrink-0" aria-hidden="true" />
            {!isCompact && <span>Kembali ke My-SUKA</span>}
          </a>
        )}

        <button
          type="button"
          onClick={handleLogout}
          aria-label="Logout"
          title={isCompact ? 'Logout' : undefined}
          className={`app-btn app-btn-secondary w-full flex items-center ${isCompact ? 'justify-center px-2' : 'gap-2.5 px-3'} min-h-[44px] text-xs font-semibold border`}
          style={{
            backgroundColor: 'var(--app-surface-muted)',
            color: 'var(--app-text)',
            borderColor: 'var(--app-border)',
            borderRadius: 'var(--app-radius-sm)',
          }}
        >
          <LogOut size={15} className="shrink-0" aria-hidden="true" />
          {!isCompact && <span>Logout</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div
      className="min-h-screen flex flex-col md:flex-row"
      style={{
        backgroundColor: 'var(--app-bg)',
        color: 'var(--app-text)',
        fontFamily: 'var(--app-font)',
      }}
    >
      {/* Top Bar Mobile untuk buka Sidebar */}
      <div
        className="md:hidden flex items-center justify-between px-4 h-14 border-b sticky top-0 z-30"
        style={{
          backgroundColor: 'var(--app-surface)',
          borderColor: 'var(--app-border)',
        }}
      >
        <button
          ref={mobileTriggerRef}
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-expanded={mobileOpen}
          aria-label="Buka menu navigasi"
          className="inline-flex items-center gap-2 min-h-[44px] px-2 -ml-2 text-sm font-semibold rounded-lg"
          style={{ color: 'var(--app-text)' }}
        >
          <Menu size={20} aria-hidden="true" />
          <span>Box Archive</span>
        </button>
        <span
          className="text-xs font-semibold px-2.5 py-1 capitalize"
          style={{
            backgroundColor: 'var(--app-primary-soft)',
            color: 'var(--app-primary-text-soft)',
            borderRadius: 'var(--app-radius-sm)',
          }}
        >
          {displayRole}
        </span>
      </div>

      {/* Sidebar Kiri Desktop */}
      <aside
        className={`hidden md:flex flex-col shrink-0 border-r app-sidebar sticky top-0 h-screen ${
          collapsed ? 'w-[76px]' : 'w-64'
        }`}
        style={{
          backgroundColor: 'var(--app-sidebar-bg, var(--app-surface))',
          borderColor: 'var(--app-border)',
        }}
      >
        {renderNavContent(collapsed)}
      </aside>

      {/* Drawer Sidebar Mobile */}
      {mobileOpen && (
        <div
          className="md:hidden fixed inset-0 z-50 flex"
          role="dialog"
          aria-modal="true"
          aria-label="Menu navigasi Box Archive"
        >
          <div
            className="app-backdrop-in fixed inset-0 bg-black/40"
            onClick={() => {
              setMobileOpen(false);
              mobileTriggerRef.current?.focus();
            }}
          />
          <aside
            className="app-drawer-in relative w-72 max-w-[85vw] h-full border-r shadow-xl z-10"
            style={{
              backgroundColor: 'var(--app-surface)',
              borderColor: 'var(--app-border)',
            }}
          >
            {renderNavContent(false)}
          </aside>
        </div>
      )}

      {/* Konten Utama */}
      <main className="flex-1 min-w-0 px-4 sm:px-6 lg:px-10 py-6 md:py-8">
        <div className="max-w-6xl mx-auto">{children || <Outlet />}</div>
      </main>
    </div>
  );
}
