// frontend/src/components/admin/AdminListingsTab.tsx
import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Eye, EyeOff, RotateCcw, Search, X, AlertCircle } from 'lucide-react';
import {
  fetchAdminBooks,
  fetchAdminBookDetail,
  moderateBook,
  forceReopenBook,
} from '../../api/admin';
import { formatPrice, getStatusBadgeClass } from '../../utils/semester';
import { useTelegram } from '../../hooks/useTelegram';
import type { Book } from '../../types';

export const AdminListingsTab: React.FC = () => {
  const queryClient = useQueryClient();
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const [inspectBookId, setInspectBookId] = useState<string | null>(null);
  const [reopenTarget, setReopenTarget] = useState<Book | null>(null);
  const [reopenReason, setReopenReason] = useState('');
  const [releaseActiveReq, setReleaseActiveReq] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-books', statusFilter, searchTerm, page],
    queryFn: () => fetchAdminBooks(statusFilter, searchTerm, page, 20),
  });

  const { data: detailData, isLoading: isDetailLoading } = useQuery({
    queryKey: ['admin-book-detail', inspectBookId],
    queryFn: () => fetchAdminBookDetail(inspectBookId!),
    enabled: !!inspectBookId,
  });

  const moderateMutation = useMutation({
    mutationFn: ({ bookId, action }: { bookId: string; action: 'hide' | 'unhide' }) => moderateBook(bookId, action),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Moderation error');
    },
  });

  const reopenMutation = useMutation({
    mutationFn: () =>
      forceReopenBook(reopenTarget!._id, {
        reason: reopenReason.trim(),
        release_active_request: releaseActiveReq,
      }),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      setReopenTarget(null);
      setReopenReason('');
      setReleaseActiveReq(false);
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      queryClient.invalidateQueries({ queryKey: ['books'] });
      queryClient.invalidateQueries({ queryKey: ['admin-pending'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      const status = err.response?.status;
      const detail = err.response?.data?.detail || 'Reopen failed';
      if (status === 409) {
        setReleaseActiveReq(true);
      }
      alert(detail);
    },
  });

  const canForceReopen = (book: Book) =>
    book.status !== 'Deleted' && book.status !== 'Sold' && (book.status !== 'Available' || !!book.admin_hidden);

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
            placeholder="စာအုပ်အမည် သို့ Seller ID..."
            style={{
              width: '100%',
              padding: '8px 10px 8px 30px',
              borderRadius: '10px',
              border: '1px solid rgba(0,0,0,0.1)',
              backgroundColor: 'var(--tg-theme-secondary-bg-color)',
              color: 'var(--tg-theme-text-color)',
              fontSize: '12.5px',
            }}
          />
        </div>
        <button type="submit" className="btn-primary" style={{ width: 'auto', padding: '8px 14px', fontSize: '12px' }}>
          ရှာမည်
        </button>
      </form>

      <div style={{ display: 'flex', gap: '6px', overflowX: 'auto', paddingBottom: '2px' }} className="no-scrollbar">
        {['all', 'Available', 'Pending', 'Delisted', 'Cancelled', 'Sold', 'Rejected', 'hidden'].map((st) => (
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
              fontSize: '11.5px',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              cursor: 'pointer',
              backgroundColor: statusFilter === st ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: statusFilter === st ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
            }}
          >
            {st === 'all' ? 'အားလုံး' : st === 'hidden' ? 'Hidden' : st}
          </button>
        ))}
      </div>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Listings ရယူနေပါသည်...</div>}

      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>
            {(error as any)?.response?.data?.detail || 'Listings ရယူ၍ မရပါ။'}
          </p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>
            ပြန်လည်ကြိုးစားမည်
          </button>
        </div>
      )}

      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
          Listing မရှိပါ။
        </div>
      )}

      {data?.items.map((book: Book) => (
        <div
          key={book._id}
          style={{
            backgroundColor: 'var(--tg-theme-secondary-bg-color)',
            padding: '12px',
            borderRadius: '12px',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px' }}>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: '13.5px', wordBreak: 'break-word' }}>{book.title}</div>
              <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)', marginTop: '2px' }}>
                Seller: {book.seller_id} · {book.major} · {formatPrice(book.price, book.is_negotiable)}
              </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '4px', flexShrink: 0 }}>
              <span className={getStatusBadgeClass(book.status)} style={{ fontSize: '10px' }}>{book.status}</span>
              {book.admin_hidden && <span style={{ fontSize: '10px', color: '#ef4444', fontWeight: 600 }}>Hidden</span>}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn-secondary"
              style={{ padding: '5px 10px', fontSize: '11px' }}
              onClick={() => setInspectBookId(book._id)}
            >
              စစ်ဆေးမည်
            </button>

            {book.admin_hidden ? (
              <button
                type="button"
                onClick={() => moderateMutation.mutate({ bookId: book._id, action: 'unhide' })}
                style={{ padding: '5px 10px', borderRadius: '8px', border: '1px solid #15803d', color: '#15803d', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
              >
                <Eye size={12} /> Unhide
              </button>
            ) : (
              <button
                type="button"
                onClick={() => moderateMutation.mutate({ bookId: book._id, action: 'hide' })}
                style={{ padding: '5px 10px', borderRadius: '8px', border: '1px solid #ef4444', color: '#ef4444', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
              >
                <EyeOff size={12} /> Hide
              </button>
            )}

            {canForceReopen(book) && (
              <button
                type="button"
                onClick={() => {
                  setReopenTarget(book);
                  setReopenReason('');
                  setReleaseActiveReq(false);
                }}
                style={{ padding: '5px 10px', borderRadius: '8px', border: '1px solid #f59e0b', color: '#d97706', background: 'transparent', fontSize: '11px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
              >
                <RotateCcw size={12} /> Force Reopen
              </button>
            )}
          </div>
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

      {/* Inspect Book Modal */}
      {inspectBookId && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', zIndex: 130, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '16px' }}>
          <div style={{ backgroundColor: 'var(--tg-theme-bg-color)', borderRadius: '16px', padding: '16px', maxWidth: '400px', width: '100%', maxHeight: '85vh', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 'bold' }}>Listing Details</h3>
              <button type="button" onClick={() => setInspectBookId(null)} style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--tg-theme-hint-color)' }}>
                <X size={20} />
              </button>
            </div>
            {isDetailLoading || !detailData ? (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: 'var(--tg-theme-hint-color)' }}>Loading...</div>
            ) : (
              <>
                <div style={{ fontSize: '12.5px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '10px', borderRadius: '10px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  <div><b>{detailData.book.title}</b></div>
                  <div>Status: {detailData.book.status} {detailData.book.admin_hidden ? '(Admin Hidden)' : ''}</div>
                  <div>Seller: {detailData.seller_name || 'N/A'} {detailData.seller_username ? `(@${detailData.seller_username})` : `(ID ${detailData.book.seller_id})`}</div>
                  {detailData.book.condition_details && <div>Details: {detailData.book.condition_details}</div>}
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '12.5px', marginBottom: '4px' }}>Related Purchase Requests ({detailData.purchase_requests.length})</div>
                  {detailData.purchase_requests.length === 0 ? (
                    <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>No purchase requests</div>
                  ) : (
                    detailData.purchase_requests.map((pr) => (
                      <div key={pr.id} style={{ fontSize: '11.5px', padding: '4px 0', borderBottom: '1px solid rgba(0,0,0,0.05)' }}>
                        Buyer {pr.buyer_username ? `@${pr.buyer_username}` : `#${pr.buyer_id}`} · <b>{pr.status}</b>
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Force Reopen Modal */}
      {reopenTarget && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.65)', zIndex: 140, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '16px' }}>
          <div style={{ backgroundColor: 'var(--tg-theme-bg-color)', borderRadius: '16px', padding: '18px', maxWidth: '350px', width: '100%', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <h3 style={{ fontSize: '15px', fontWeight: 'bold' }}>Force Reopen Listing</h3>
            <div style={{ fontSize: '12.5px', color: 'var(--tg-theme-hint-color)' }}>
              <b>{reopenTarget.title}</b> (Current: {reopenTarget.status}) ကို Available အဖြစ် ပြန်ဖွင့်မည်။
            </div>
            <div>
              <label style={{ fontSize: '12px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>အကြောင်းရင်း *</label>
              <textarea
                rows={3}
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
                placeholder="ဥပမာ - ဝယ်သူ/ရောင်းသူ အကြာကြီး ဆက်သွယ်မှုမရှိသဖြင့် ပြန်ဖွင့်သည်"
                style={{ width: '100%', padding: '8px', borderRadius: '8px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', border: '1px solid rgba(0,0,0,0.1)', resize: 'none' }}
              />
            </div>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '12px', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={releaseActiveReq}
                onChange={(e) => setReleaseActiveReq(e.target.checked)}
              />
              <span>Active Pending Purchase Request ရှိပါက ပိတ်ပြီး ပြန်ဖွင့်မည်</span>
            </label>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button type="button" className="btn-secondary" style={{ flex: 1 }} onClick={() => setReopenTarget(null)} disabled={reopenMutation.isPending}>
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1, backgroundColor: '#d97706' }}
                disabled={reopenMutation.isPending || reopenReason.trim().length < 3}
                onClick={() => reopenMutation.mutate()}
              >
                {reopenMutation.isPending ? 'Processing...' : 'Confirm Reopen'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
