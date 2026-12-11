// frontend/src/pages/AdminPage.tsx
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ShieldAlert,
  Users,
  BookOpen,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import { fetchAdminStats } from '../api/admin';
import { useAuth } from '../context/AuthContext';
import { AdminUsersTab } from '../components/admin/AdminUsersTab';
import { AdminListingsTab } from '../components/admin/AdminListingsTab';
import { AdminPendingTab } from '../components/admin/AdminPendingTab';
import { AdminReportsTab } from '../components/admin/AdminReportsTab';
import { AdminPurchaseRequestsTab, AdminAuditLogsTab } from '../components/admin/AdminSecondaryTabs';

type AdminTab = 'overview' | 'users' | 'books' | 'pending' | 'requests' | 'reports' | 'audit';

export const AdminPage: React.FC = () => {
  const navigate = useNavigate();
  const { isAdmin, isLoading: isAuthLoading } = useAuth();
  const [activeTab, setActiveTab] = useState<AdminTab>('overview');

  const {
    data: stats,
    isLoading: isStatsLoading,
    isError: isStatsError,
    error: statsError,
    refetch: refetchStats,
    isRefetching,
  } = useQuery({
    queryKey: ['admin-stats'],
    queryFn: fetchAdminStats,
    enabled: isAdmin,
  });

  if (isAuthLoading) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
        ခွင့်ပြုချက် စစ်ဆေးနေပါသည်...
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 20px' }}>
        <ShieldAlert size={48} color="#ef4444" style={{ margin: '0 auto 16px' }} />
        <h2 style={{ fontSize: '18px', fontWeight: 'bold', marginBottom: '8px' }}>⛔ ခွင့်ပြုချက် မရှိပါ</h2>
        <p style={{ fontSize: '14px', color: 'var(--tg-theme-hint-color)', marginBottom: '16px' }}>
          ဤ Dashboard သည် Administrator သီးသန့် ဖြစ်ပါသည်။
        </p>
        <button className="btn-secondary" onClick={() => navigate('/')}>
          ပင်မစာမျက်နှာသို့
        </button>
      </div>
    );
  }

  const tabs: { key: AdminTab; label: string }[] = [
    { key: 'overview', label: 'Overview' },
    { key: 'users', label: `Users (${stats?.total_users ?? '-'})` },
    { key: 'books', label: 'Listings' },
    { key: 'pending', label: `Pending (${(stats?.pending_approval_books ?? 0) + (stats?.pending_books ?? 0)})` },
    { key: 'requests', label: `Requests (${stats?.pending_requests ?? 0})` },
    { key: 'reports', label: `Reports (${(stats?.open_reports ?? 0) + (stats?.under_review_reports ?? 0)})` },
    { key: 'audit', label: 'Audit Logs' },
  ];

  const isForbidden = (statsError as any)?.response?.status === 401 || (statsError as any)?.response?.status === 403;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', paddingBottom: '32px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <ShieldAlert size={20} color="#ef4444" />
          <h1 style={{ fontSize: '18px', fontWeight: 'bold' }}>Admin Dashboard</h1>
        </div>
        <button
          type="button"
          onClick={() => refetchStats()}
          aria-label="Refresh admin stats"
          style={{
            padding: '6px 10px',
            borderRadius: '8px',
            border: 'none',
            background: 'var(--tg-theme-secondary-bg-color)',
            color: 'var(--tg-theme-hint-color)',
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '4px',
            fontSize: '12px',
          }}
        >
          <RefreshCw size={14} className={isRefetching ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {/* Scrollable Navigation Tabs */}
      <div
        className="no-scrollbar"
        style={{
          display: 'flex',
          gap: '6px',
          overflowX: 'auto',
          borderBottom: '1px solid rgba(128,128,128,0.18)',
          paddingBottom: '8px',
        }}
      >
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setActiveTab(t.key)}
            style={{
              padding: '7px 12px',
              borderRadius: '10px',
              border: 'none',
              backgroundColor: activeTab === t.key ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: activeTab === t.key ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
              fontSize: '12px',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              cursor: 'pointer',
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Overview Tab */}
      {activeTab === 'overview' && (
        <>
          {isStatsLoading && (
            <div style={{ textAlign: 'center', padding: '36px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
              Marketplace စာရင်းအချက်အလက်များကို ရယူနေပါသည်...
            </div>
          )}

          {isStatsError && (
            <div style={{ padding: '20px', borderRadius: '12px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
              <AlertCircle size={30} color="#ef4444" style={{ margin: '0 auto 8px' }} />
              <div style={{ fontWeight: 700, fontSize: '14px', color: '#ef4444', marginBottom: '4px' }}>
                {isForbidden ? '⛔ Admin ခွင့်ပြုချက် အတည်ပြု၍ မရပါ' : 'Backend API ချိတ်ဆက်မှု အမှားဖြစ်ပေါ်နေပါသည်'}
              </div>
              <p style={{ fontSize: '12px', color: 'var(--tg-theme-hint-color)', marginBottom: '12px' }}>
                {(statsError as any)?.response?.data?.detail || (statsError as Error)?.message || 'Failed to load admin statistics'}
              </p>
              <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '7px 14px' }} onClick={() => refetchStats()}>
                ပြန်လည်ကြိုးစားမည်
              </button>
            </div>
          )}

          {!isStatsLoading && !isStatsError && stats && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '6px', color: 'var(--tg-theme-hint-color)' }}>
                    <Users size={15} />
                    <span style={{ fontSize: '12px' }}>Registered Users</span>
                  </div>
                  <div style={{ fontSize: '20px', fontWeight: 'bold' }}>{stats.total_users}</div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Active: {stats.active_users} · Banned: <span style={{ color: stats.banned_users > 0 ? '#ef4444' : 'inherit' }}>{stats.banned_users}</span>
                  </div>
                </div>

                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '6px', color: 'var(--tg-theme-hint-color)' }}>
                    <BookOpen size={15} />
                    <span style={{ fontSize: '12px' }}>Total Listings</span>
                  </div>
                  <div style={{ fontSize: '20px', fontWeight: 'bold' }}>{stats.total_books}</div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Active: {stats.available_books} · Delisted: {stats.delisted_books}
                  </div>
                </div>

                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ fontSize: '12px', color: '#c2410c', marginBottom: '4px' }}>Pending Listings</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold' }}>
                    {stats.pending_books + stats.pending_approval_books}
                  </div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Approval: {stats.pending_approval_books} · Deal: {stats.pending_books}
                  </div>
                </div>

                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ fontSize: '12px', color: '#4338ca', marginBottom: '4px' }}>Sold & Favorites</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold' }}>{stats.sold_books} Sold</div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Total Favorites: {stats.total_favorites}
                  </div>
                </div>

                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ fontSize: '12px', color: '#0284c7', marginBottom: '4px' }}>Purchase Requests</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold' }}>{stats.total_purchase_requests}</div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Pending: {stats.pending_requests}
                  </div>
                </div>

                <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px' }}>
                  <div style={{ fontSize: '12px', color: '#ef4444', marginBottom: '4px' }}>Reports Queue</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold' }}>{stats.open_reports} Open</div>
                  <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                    Under Review: {stats.under_review_reports}
                  </div>
                </div>
              </div>

              {/* Recent Marketplace Activity */}
              <div>
                <h2 style={{ fontSize: '14px', fontWeight: 700, marginBottom: '8px' }}>Recent Marketplace Activity</h2>
                {stats.recent_activity.length === 0 ? (
                  <div style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '16px', borderRadius: '10px', textAlign: 'center', fontSize: '12px', color: 'var(--tg-theme-hint-color)' }}>
                    မကြာသေးမီက လုပ်ဆောင်ချက် မှတ်တမ်း မရှိသေးပါ။
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                    {stats.recent_activity.map((act) => (
                      <div
                        key={act.id}
                        style={{
                          backgroundColor: 'var(--tg-theme-secondary-bg-color)',
                          padding: '9px 12px',
                          borderRadius: '10px',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: '8px',
                          fontSize: '12px',
                        }}
                      >
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 600 }}>{act.event_type}</div>
                          <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                            {act.actor_role} {act.actor_id ? `#${act.actor_id}` : ''}
                            {act.details?.title ? ` · ${act.details.title}` : ''}
                          </div>
                        </div>
                        <span style={{ fontSize: '10.5px', color: 'var(--tg-theme-hint-color)', flexShrink: 0 }}>
                          {new Date(act.created_at).toLocaleDateString()}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'users' && <AdminUsersTab />}
      {activeTab === 'books' && <AdminListingsTab />}
      {activeTab === 'pending' && <AdminPendingTab />}
      {activeTab === 'requests' && <AdminPurchaseRequestsTab />}
      {activeTab === 'reports' && <AdminReportsTab />}
      {activeTab === 'audit' && <AdminAuditLogsTab />}
    </div>
  );
};
