// frontend/src/components/admin/AdminReportsTab.tsx
import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckCircle, XCircle, Eye, Ban, Search, AlertCircle } from 'lucide-react';
import { fetchReports, resolveReport, banAdminUser, type ReportItem } from '../../api/admin';
import { useTelegram } from '../../hooks/useTelegram';

export const AdminReportsTab: React.FC = () => {
  const queryClient = useQueryClient();
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const [statusFilter, setStatusFilter] = useState<'Open' | 'UnderReview' | 'Resolved' | 'Dismissed' | 'all'>('Open');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-reports', statusFilter, categoryFilter, searchTerm, page],
    queryFn: () =>
      fetchReports({
        status: statusFilter,
        category: categoryFilter !== 'all' ? categoryFilter : undefined,
        search: searchTerm || undefined,
        page,
        page_size: 20,
      }),
  });

  const reportMutation = useMutation({
    mutationFn: ({
      reportId,
      resolution,
      admin_notes,
    }: {
      reportId: string;
      resolution: 'UnderReview' | 'Resolved' | 'Dismissed';
      admin_notes?: string;
    }) => resolveReport(reportId, resolution, admin_notes),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-reports'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Failed to update report');
    },
  });

  const quickBanMutation = useMutation({
    mutationFn: ({ userId, reason }: { userId: number; reason: string }) =>
      banAdminUser(userId, { reason, duration_hours: 168 }),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-users'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Ban failed');
    },
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setSearchTerm(searchInput.trim());
        }}
        style={{ display: 'flex', gap: '6px' }}
      >
        <div style={{ position: 'relative', flex: 1 }}>
          <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--tg-theme-hint-color)' }} />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Username, User ID, or Title..."
            style={{ width: '100%', padding: '8px 10px 8px 30px', borderRadius: '10px', border: '1px solid rgba(0,0,0,0.1)', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', fontSize: '12.5px' }}
          />
        </div>
        <button type="submit" className="btn-primary" style={{ width: 'auto', padding: '8px 14px', fontSize: '12px' }}>
          ရှာမည်
        </button>
      </form>

      {/* Status Filter */}
      <div style={{ display: 'flex', gap: '6px', overflowX: 'auto' }} className="no-scrollbar">
        {(['Open', 'UnderReview', 'Resolved', 'Dismissed', 'all'] as const).map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => {
              setStatusFilter(st);
              setPage(1);
            }}
            style={{
              padding: '5px 10px',
              borderRadius: '14px',
              fontSize: '11.5px',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              border: 'none',
              backgroundColor: statusFilter === st ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: statusFilter === st ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
              cursor: 'pointer',
            }}
          >
            {st === 'all' ? 'All' : st}
          </button>
        ))}
      </div>

      {/* Category Filter */}
      <select
        value={categoryFilter}
        onChange={(e) => {
          setCategoryFilter(e.target.value);
          setPage(1);
        }}
        style={{ padding: '7px 10px', borderRadius: '8px', border: '1px solid rgba(0,0,0,0.1)', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', fontSize: '12px' }}
      >
        <option value="all">All Categories</option>
        <option value="spam_buyer">Spam Buyer</option>
        <option value="suspicious_seller">Suspicious Seller</option>
        <option value="fake">Fake Listing</option>
        <option value="scam">Scam Attempt</option>
        <option value="harassment">Harassment</option>
        <option value="wrong_major">Wrong Major</option>
        <option value="other">Other</option>
      </select>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Reports ရယူနေပါသည်...</div>}

      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>
            {(error as any)?.response?.data?.detail || 'Reports ရယူ၍ မရပါ။'}
          </p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>
            ပြန်လည်ကြိုးစားမည်
          </button>
        </div>
      )}

      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
          Report မရှိပါ။
        </div>
      )}

      {data?.items.map((rep: ReportItem) => {
        const targetId = rep.target_user_id ?? rep.seller_id;
        return (
          <div
            key={rep.id}
            style={{
              backgroundColor: 'var(--tg-theme-secondary-bg-color)',
              padding: '12px',
              borderRadius: '12px',
              display: 'flex',
              flexDirection: 'column',
              gap: '6px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px' }}>
              <span style={{ fontWeight: 600, fontSize: '13.5px', wordBreak: 'break-word' }}>
                [{rep.target_type.toUpperCase()}] {rep.book_title}
              </span>
              <span
                style={{
                  fontSize: '11px',
                  fontWeight: 600,
                  flexShrink: 0,
                  color: rep.status === 'Open' ? '#ef4444' : rep.status === 'UnderReview' ? '#d97706' : '#15803d',
                }}
              >
                {rep.status}
              </span>
            </div>

            <div style={{ fontSize: '12px' }}>
              <b>Category:</b> {rep.reason_label}
            </div>
            {rep.description && (
              <div style={{ fontSize: '12px', backgroundColor: 'var(--tg-theme-bg-color)', padding: '8px', borderRadius: '8px', wordBreak: 'break-word' }}>
                {rep.description}
              </div>
            )}
            <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
              Reporter: {rep.reporter_username ? `@${rep.reporter_username}` : `#${rep.reporter_id}`} · Target: {rep.target_username ? `@${rep.target_username}` : `#${targetId}`}
            </div>

            {(rep.status === 'Open' || rep.status === 'UnderReview') && (
              <div style={{ display: 'flex', gap: '6px', marginTop: '4px', flexWrap: 'wrap' }}>
                {rep.status === 'Open' && (
                  <button
                    type="button"
                    onClick={() => reportMutation.mutate({ reportId: rep.id, resolution: 'UnderReview' })}
                    style={{ padding: '6px 8px', borderRadius: '6px', border: '1px solid #d97706', color: '#d97706', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                  >
                    <Eye size={12} /> Under Review
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => reportMutation.mutate({ reportId: rep.id, resolution: 'Resolved' })}
                  style={{ flex: 1, padding: '6px 8px', borderRadius: '6px', border: '1px solid #15803d', color: '#15803d', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}
                >
                  <CheckCircle size={12} /> Resolve
                </button>
                <button
                  type="button"
                  onClick={() => reportMutation.mutate({ reportId: rep.id, resolution: 'Dismissed' })}
                  style={{ flex: 1, padding: '6px 8px', borderRadius: '6px', border: '1px solid var(--tg-theme-hint-color)', color: 'var(--tg-theme-hint-color)', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}
                >
                  <XCircle size={12} /> Dismiss
                </button>
                {targetId > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      const reason = window.prompt(`User #${targetId} ကို 7 Days Ban ပြုလုပ်ရသည့် အကြောင်းရင်း:`, rep.reason_label);
                      if (reason && reason.trim().length >= 3) {
                        quickBanMutation.mutate({ userId: targetId, reason: reason.trim() });
                      }
                    }}
                    style={{ padding: '6px 8px', borderRadius: '6px', border: '1px solid #ef4444', color: '#ef4444', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                  >
                    <Ban size={12} /> Ban 7d
                  </button>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
