// frontend/src/components/admin/AdminPendingTab.tsx
import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckCircle, XCircle, RotateCcw, Search, AlertCircle } from 'lucide-react';
import {
  fetchPendingListings,
  approvePendingListing,
  rejectPendingListing,
  forceReopenBook,
  type PendingListingItem,
} from '../../api/admin';
import { getPhotoUrl } from '../../api/books';
import { formatPrice, formatSemesterDisplay } from '../../utils/semester';
import { useTelegram } from '../../hooks/useTelegram';

export const AdminPendingTab: React.FC = () => {
  const queryClient = useQueryClient();
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const [kind, setKind] = useState<'all' | 'approval' | 'transaction'>('all');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const [rejectTarget, setRejectTarget] = useState<PendingListingItem | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-pending', kind, searchTerm, page],
    queryFn: () => fetchPendingListings({ kind, search: searchTerm || undefined, page, page_size: 20 }),
  });

  const approveMutation = useMutation({
    mutationFn: (bookId: string) => approvePendingListing(bookId),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-pending'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Approve failed');
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () => rejectPendingListing(rejectTarget!._id, rejectReason.trim()),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      setRejectTarget(null);
      setRejectReason('');
      queryClient.invalidateQueries({ queryKey: ['admin-pending'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Reject failed');
    },
  });

  const releaseMutation = useMutation({
    mutationFn: ({ bookId, reason }: { bookId: string; reason: string }) =>
      forceReopenBook(bookId, { reason, release_active_request: true }),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-pending'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      queryClient.invalidateQueries({ queryKey: ['admin-books'] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Release failed');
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
            placeholder="Search pending title or Seller ID..."
            style={{ width: '100%', padding: '8px 10px 8px 30px', borderRadius: '10px', border: '1px solid rgba(0,0,0,0.1)', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', fontSize: '12.5px' }}
          />
        </div>
        <button type="submit" className="btn-primary" style={{ width: 'auto', padding: '8px 14px', fontSize: '12px' }}>
          ရှာမည်
        </button>
      </form>

      <div style={{ display: 'flex', gap: '6px' }}>
        {([
          { key: 'all', label: 'အားလုံး' },
          { key: 'approval', label: 'Approval Queue' },
          { key: 'transaction', label: 'Pending Transactions' },
        ] as const).map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => {
              setKind(item.key);
              setPage(1);
            }}
            style={{
              padding: '5px 10px',
              borderRadius: '14px',
              border: 'none',
              fontSize: '11.5px',
              fontWeight: 600,
              cursor: 'pointer',
              backgroundColor: kind === item.key ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: kind === item.key ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Pending Listings ရယူနေပါသည်...</div>}

      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>
            {(error as any)?.response?.data?.detail || 'Pending queue ရယူ၍ မရပါ။'}
          </p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>
            ပြန်လည်ကြိုးစားမည်
          </button>
        </div>
      )}

      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
          စစ်ဆေးရန် Pending Listing မရှိပါ။
        </div>
      )}

      {data?.items.map((book) => {
        const photoCount = book.photo_count ?? (book.has_photos ? 1 : 0);
        return (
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
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '8px' }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: '14px' }}>{book.title}</div>
                <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)', marginTop: '2px' }}>
                  {book.major} · Year {book.year} · {formatSemesterDisplay(book.year, book.semester)} · {formatPrice(book.price, book.is_negotiable)}
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>
                  Seller: {book.seller_name || 'N/A'} {book.seller_username ? `(@${book.seller_username})` : `(ID ${book.seller_id})`}
                </div>
              </div>
              <span className="badge badge-pending" style={{ fontSize: '10px', flexShrink: 0 }}>
                {book.status}
              </span>
            </div>

            {book.condition_details && (
              <div style={{ fontSize: '12px', backgroundColor: 'var(--tg-theme-bg-color)', padding: '8px', borderRadius: '8px' }}>
                {book.condition_details}
              </div>
            )}

            {photoCount > 0 && (
              <div style={{ display: 'flex', gap: '6px', overflowX: 'auto' }}>
                {Array.from({ length: Math.min(4, photoCount) }).map((_, idx) => (
                  <img
                    key={idx}
                    src={getPhotoUrl(book._id, idx)}
                    alt=""
                    style={{ width: '56px', height: '56px', borderRadius: '8px', objectFit: 'cover', flexShrink: 0 }}
                    loading="lazy"
                  />
                ))}
              </div>
            )}

            <div style={{ display: 'flex', gap: '8px', marginTop: '2px' }}>
              {book.status === 'PendingApproval' ? (
                <>
                  <button
                    type="button"
                    disabled={approveMutation.isPending}
                    onClick={() => {
                      if (window.confirm(`"${book.title}" ကို Approve လုပ်ပြီး Channel သို့ တင်မည်လား?`)) {
                        approveMutation.mutate(book._id);
                      }
                    }}
                    style={{ flex: 1, padding: '7px', borderRadius: '8px', border: '1px solid #15803d', color: '#15803d', background: 'transparent', fontSize: '12px', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}
                  >
                    <CheckCircle size={13} /> Approve & Publish
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setRejectTarget(book);
                      setRejectReason('');
                    }}
                    style={{ flex: 1, padding: '7px', borderRadius: '8px', border: '1px solid #ef4444', color: '#ef4444', background: 'transparent', fontSize: '12px', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}
                  >
                    <XCircle size={13} /> Reject
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  disabled={releaseMutation.isPending}
                  onClick={() => {
                    const reason = window.prompt('Pending Transaction ကို Force Reopen ပြုလုပ်ရသည့် အကြောင်းရင်း:');
                    if (reason && reason.trim().length >= 3) {
                      releaseMutation.mutate({ bookId: book._id, reason: reason.trim() });
                    }
                  }}
                  style={{ flex: 1, padding: '7px', borderRadius: '8px', border: '1px solid #d97706', color: '#d97706', background: 'transparent', fontSize: '12px', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}
                >
                  <RotateCcw size={13} /> Release & Reopen
                </button>
              )}
            </div>
          </div>
        );
      })}

      {/* Reject Reason Modal */}
      {rejectTarget && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.65)', zIndex: 140, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '16px' }}>
          <div style={{ backgroundColor: 'var(--tg-theme-bg-color)', borderRadius: '16px', padding: '18px', maxWidth: '340px', width: '100%', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <h3 style={{ fontSize: '15px', fontWeight: 'bold', color: '#ef4444' }}>Reject Listing</h3>
            <div style={{ fontSize: '12.5px', color: 'var(--tg-theme-hint-color)' }}>{rejectTarget.title}</div>
            <textarea
              rows={3}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="ငြင်းပယ်ရသည့် အကြောင်းရင်း..."
              style={{ width: '100%', padding: '8px', borderRadius: '8px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', border: '1px solid rgba(0,0,0,0.1)', resize: 'none' }}
            />
            <div style={{ display: 'flex', gap: '8px' }}>
              <button type="button" className="btn-secondary" style={{ flex: 1 }} onClick={() => setRejectTarget(null)} disabled={rejectMutation.isPending}>
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1, backgroundColor: '#ef4444' }}
                disabled={rejectMutation.isPending || rejectReason.trim().length < 3}
                onClick={() => rejectMutation.mutate()}
              >
                {rejectMutation.isPending ? 'Rejecting...' : 'Confirm Reject'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
