// frontend/src/components/admin/AdminSecondaryTabs.tsx
import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Search, RotateCcw, AlertCircle } from 'lucide-react';
import { fetchAdminPurchaseRequests, fetchAuditLogs, forceReopenBook } from '../../api/admin';
import { useTelegram } from '../../hooks/useTelegram';

export const AdminPurchaseRequestsTab: React.FC = () => {
  const queryClient = useQueryClient();
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const [statusFilter, setStatusFilter] = useState('all');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-purchase-requests', statusFilter, searchTerm, page],
    queryFn: () => fetchAdminPurchaseRequests({ status: statusFilter, search: searchTerm || undefined, page, page_size: 20 }),
  });

  const reopenMutation = useMutation({
    mutationFn: ({ bookId, reason }: { bookId: string; reason: string }) =>
      forceReopenBook(bookId, { reason, release_active_request: true }),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-purchase-requests'] });
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Reopen failed');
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
            placeholder="Title, Username, or User ID..."
            style={{ width: '100%', padding: '8px 10px 8px 30px', borderRadius: '10px', border: '1px solid rgba(0,0,0,0.1)', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', fontSize: '12.5px' }}
          />
        </div>
        <button type="submit" className="btn-primary" style={{ width: 'auto', padding: '8px 14px', fontSize: '12px' }}>
          ရှာမည်
        </button>
      </form>

      <div style={{ display: 'flex', gap: '6px', overflowX: 'auto' }} className="no-scrollbar">
        {['all', 'Pending', 'Sold', 'CancelledByBuyer', 'CancelledBySeller', 'BuyerUnresponsive', 'ReleasedByAdmin'].map((st) => (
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
              border: 'none',
              fontSize: '11px',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              cursor: 'pointer',
              backgroundColor: statusFilter === st ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: statusFilter === st ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
            }}
          >
            {st}
          </button>
        ))}
      </div>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Loading requests...</div>}
      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>{(error as any)?.response?.data?.detail || 'Requests load failed'}</p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>Retry</button>
        </div>
      )}
      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Purchase Request မရှိပါ။</div>
      )}

      {data?.items.map((pr) => (
        <div key={pr.id} style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '12px', borderRadius: '12px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px' }}>
            <span style={{ fontWeight: 600, fontSize: '13px' }}>{pr.book_title}</span>
            <span style={{ fontSize: '11px', fontWeight: 600, color: pr.status === 'Pending' ? '#d97706' : 'var(--tg-theme-hint-color)' }}>{pr.status}</span>
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>
            Buyer: {pr.buyer_username ? `@${pr.buyer_username}` : `#${pr.buyer_id}`} → Seller: {pr.seller_username ? `@${pr.seller_username}` : `#${pr.seller_id}`}
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
            <span>{new Date(pr.created_at).toLocaleString()}</span>
            {pr.status === 'Pending' && pr.book_status !== 'Sold' && pr.book_status !== 'Deleted' && (
              <button
                type="button"
                onClick={() => {
                  const reason = window.prompt('Pending Request ကို ပိတ်ပြီး Listing ပြန်ဖွင့်ရသည့် အကြောင်းရင်း:');
                  if (reason && reason.trim().length >= 3) {
                    reopenMutation.mutate({ bookId: pr.book_id, reason: reason.trim() });
                  }
                }}
                style={{ padding: '4px 8px', borderRadius: '6px', border: '1px solid #d97706', color: '#d97706', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
              >
                <RotateCcw size={11} /> Release & Reopen
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
};

export const AdminAuditLogsTab: React.FC = () => {
  const [eventFilter, setEventFilter] = useState('all');
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-audit-logs', eventFilter, page],
    queryFn: () => fetchAuditLogs({ event_type: eventFilter !== 'all' ? eventFilter : undefined, page, page_size: 25 }),
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <select
        value={eventFilter}
        onChange={(e) => {
          setEventFilter(e.target.value);
          setPage(1);
        }}
        style={{ padding: '8px 10px', borderRadius: '8px', border: '1px solid rgba(0,0,0,0.1)', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', fontSize: '12px' }}
      >
        <option value="all">All Audit Events</option>
        <option value="admin_ban_user">User Ban</option>
        <option value="admin_unban_user">User Unban</option>
        <option value="admin_force_reopen_book">Force Reopen Listing</option>
        <option value="admin_approve_listing">Approve Listing</option>
        <option value="admin_reject_listing">Reject Listing</option>
        <option value="admin_resolve_report">Resolve Report</option>
        <option value="admin_hide_book">Hide Book</option>
        <option value="admin_unhide_book">Unhide Book</option>
        <option value="user_report_submitted">User Report Submitted</option>
      </select>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Loading audit logs...</div>}
      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>{(error as any)?.response?.data?.detail || 'Audit logs failed'}</p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>Retry</button>
        </div>
      )}
      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Audit Log မရှိပါ။</div>
      )}

      {data?.items.map((log) => (
        <div key={log.id} style={{ backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '10px 12px', borderRadius: '10px', fontSize: '12px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px' }}>
            <span style={{ fontWeight: 700 }}>{log.event_type}</span>
            <span style={{ fontSize: '10.5px', color: 'var(--tg-theme-hint-color)' }}>{new Date(log.created_at).toLocaleString()}</span>
          </div>
          <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
            Actor: {log.actor_role} {log.actor_id ? `#${log.actor_id}` : ''} {log.book_id ? `· Book ${log.book_id.slice(-6)}` : ''}
          </div>
          {log.details && Object.keys(log.details).length > 0 && (
            <div style={{ fontSize: '11px', backgroundColor: 'var(--tg-theme-bg-color)', padding: '6px 8px', borderRadius: '6px', wordBreak: 'break-word' }}>
              {Object.entries(log.details)
                .filter(([, v]) => v !== null && v !== undefined)
                .map(([k, v]) => `${k}: ${String(v)}`)
                .join(' · ')}
            </div>
          )}
        </div>
      ))}

      {data && (page > 1 || data.has_next) && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <button type="button" className="btn-secondary" style={{ padding: '6px 12px', fontSize: '12px' }} disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
            ယခင်
          </button>
          <span style={{ fontSize: '12px', color: 'var(--tg-theme-hint-color)' }}>Page {page}</span>
          <button type="button" className="btn-secondary" style={{ padding: '6px 12px', fontSize: '12px' }} disabled={!data.has_next} onClick={() => setPage((p) => p + 1)}>
            နောက်
          </button>
        </div>
      )}
    </div>
  );
};
