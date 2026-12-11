// frontend/src/components/admin/AdminUsersTab.tsx
import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Search, Ban, ShieldCheck, UserCheck, X, AlertCircle } from 'lucide-react';
import {
  fetchAdminUsers,
  fetchAdminUserDetail,
  banAdminUser,
  unbanAdminUser,
  type AdminUserItem,
} from '../../api/admin';
import { useTelegram } from '../../hooks/useTelegram';

export const AdminUsersTab: React.FC = () => {
  const queryClient = useQueryClient();
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'banned'>('all');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [page, setPage] = useState(1);

  const [selectedUserId, setSelectedUserId] = useState<number | null>(null);
  const [banTarget, setBanTarget] = useState<AdminUserItem | null>(null);
  const [banType, setBanType] = useState<'temporary' | 'permanent'>('temporary');
  const [banHours, setBanHours] = useState<string>('24');
  const [banReason, setBanReason] = useState('');

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-users', statusFilter, searchTerm, page],
    queryFn: () => fetchAdminUsers({ status: statusFilter, search: searchTerm || undefined, page, page_size: 20 }),
  });

  const { data: userDetail, isLoading: isDetailLoading } = useQuery({
    queryKey: ['admin-user-detail', selectedUserId],
    queryFn: () => fetchAdminUserDetail(selectedUserId!),
    enabled: selectedUserId !== null,
  });

  const banMutation = useMutation({
    mutationFn: () =>
      banAdminUser(banTarget!.user_id, {
        reason: banReason.trim(),
        duration_hours: banType === 'temporary' ? Math.max(1, parseInt(banHours, 10) || 24) : null,
      }),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      setBanTarget(null);
      setBanReason('');
      queryClient.invalidateQueries({ queryKey: ['admin-users'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      queryClient.invalidateQueries({ queryKey: ['admin-user-detail', banTarget?.user_id] });
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Ban action failed');
    },
  });

  const unbanMutation = useMutation({
    mutationFn: (userId: number) => unbanAdminUser(userId, 'Admin unbanned from dashboard'),
    onSuccess: (res) => {
      triggerSuccess();
      alert(res.message);
      queryClient.invalidateQueries({ queryKey: ['admin-users'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
      if (selectedUserId) {
        queryClient.invalidateQueries({ queryKey: ['admin-user-detail', selectedUserId] });
      }
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      alert(err.response?.data?.detail || 'Unban failed');
    },
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      {/* Search Bar */}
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
            placeholder="Username, Name, or Telegram ID..."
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

      {/* Filter Pills */}
      <div style={{ display: 'flex', gap: '6px' }}>
        {(['all', 'active', 'banned'] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => {
              setStatusFilter(f);
              setPage(1);
            }}
            style={{
              padding: '5px 12px',
              borderRadius: '14px',
              border: 'none',
              fontSize: '12px',
              fontWeight: 600,
              cursor: 'pointer',
              backgroundColor: statusFilter === f ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
              color: statusFilter === f ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
            }}
          >
            {f === 'all' ? 'အားလုံး' : f === 'active' ? 'Active' : 'Banned'}
          </button>
        ))}
      </div>

      {isLoading && <div style={{ textAlign: 'center', padding: '24px', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>Users စာရင်း ရယူနေပါသည်...</div>}

      {isError && (
        <div style={{ padding: '16px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.1)', textAlign: 'center' }}>
          <AlertCircle size={24} color="#ef4444" style={{ margin: '0 auto 6px' }} />
          <p style={{ fontSize: '12.5px', color: '#ef4444', marginBottom: '8px' }}>
            {(error as any)?.response?.data?.detail || 'Users ဒေတာ ရယူ၍ မရပါ။'}
          </p>
          <button type="button" className="btn-secondary" style={{ fontSize: '12px', padding: '6px 12px' }} onClick={() => refetch()}>
            ပြန်လည်ကြိုးစားမည်
          </button>
        </div>
      )}

      {!isLoading && !isError && data?.items.length === 0 && (
        <div style={{ textAlign: 'center', padding: '32px 0', color: 'var(--tg-theme-hint-color)', fontSize: '13px' }}>
          ကိုက်ညီသော အသုံးပြုသူ မရှိပါ။
        </div>
      )}

      {data?.items.map((u) => (
        <div
          key={u.user_id}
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
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: '13.5px', display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                <span>{[u.first_name, u.last_name].filter(Boolean).join(' ') || 'Unnamed User'}</span>
                {u.username && <span style={{ fontSize: '12px', color: 'var(--tg-theme-link-color)' }}>@{u.username}</span>}
                {u.is_admin && (
                  <span className="badge badge-sold" style={{ fontSize: '10px' }}>
                    <ShieldCheck size={10} style={{ marginRight: '3px' }} /> Admin
                  </span>
                )}
                {u.is_banned && (
                  <span className="badge badge-delisted" style={{ fontSize: '10px' }}>
                    {u.ban_type === 'temporary' ? 'Temp Banned' : 'Banned'}
                  </span>
                )}
              </div>
              <div style={{ fontSize: '11px', color: 'var(--tg-theme-hint-color)', marginTop: '2px' }}>
                ID: {u.user_id} · Listings: {u.listings_count} · Purchases: {u.purchases_count} · Reports: {u.reports_against_count}
              </div>
              {u.is_banned && u.ban_reason && (
                <div style={{ fontSize: '11px', color: '#ef4444', marginTop: '4px' }}>
                  Ban reason: {u.ban_reason}
                  {u.ban_expires_at ? ` (Until ${new Date(u.ban_expires_at).toLocaleString()})` : ''}
                </div>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn-secondary"
              style={{ padding: '5px 10px', fontSize: '11px', flex: 1 }}
              onClick={() => setSelectedUserId(u.user_id)}
            >
              အသေးစိတ်ကြည့်မည်
            </button>
            {!u.is_admin && (
              u.is_banned ? (
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm(`User ${u.user_id} ကို Unban ပြုလုပ်မည်လား?`)) {
                      unbanMutation.mutate(u.user_id);
                    }
                  }}
                  disabled={unbanMutation.isPending}
                  style={{
                    padding: '5px 10px',
                    borderRadius: '8px',
                    border: '1px solid #15803d',
                    color: '#15803d',
                    background: 'transparent',
                    fontSize: '11px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  <UserCheck size={12} /> Unban
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setBanTarget(u);
                    setBanType('temporary');
                    setBanHours('24');
                    setBanReason('');
                  }}
                  style={{
                    padding: '5px 10px',
                    borderRadius: '8px',
                    border: '1px solid #ef4444',
                    color: '#ef4444',
                    background: 'transparent',
                    fontSize: '11px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  <Ban size={12} /> Ban User
                </button>
              )
            )}
          </div>
        </div>
      ))}

      {/* Pagination */}
      {data && (page > 1 || data.has_next) && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '4px' }}>
          <button type="button" className="btn-secondary" style={{ padding: '6px 12px', fontSize: '12px' }} disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
            ယခင်
          </button>
          <span style={{ fontSize: '12px', color: 'var(--tg-theme-hint-color)' }}>Page {page}</span>
          <button type="button" className="btn-secondary" style={{ padding: '6px 12px', fontSize: '12px' }} disabled={!data.has_next} onClick={() => setPage((p) => p + 1)}>
            နောက်
          </button>
        </div>
      )}

      {/* User Detail Modal */}
      {selectedUserId !== null && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', zIndex: 130, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '16px' }}>
          <div style={{ backgroundColor: 'var(--tg-theme-bg-color)', borderRadius: '16px', padding: '16px', maxWidth: '400px', width: '100%', maxHeight: '85vh', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 'bold' }}>User #{selectedUserId}</h3>
              <button type="button" onClick={() => setSelectedUserId(null)} style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--tg-theme-hint-color)' }}>
                <X size={20} />
              </button>
            </div>
            {isDetailLoading || !userDetail ? (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: 'var(--tg-theme-hint-color)' }}>Loading...</div>
            ) : (
              <>
                <div style={{ fontSize: '12.5px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', padding: '10px', borderRadius: '10px' }}>
                  <div><b>Name:</b> {[userDetail.first_name, userDetail.last_name].filter(Boolean).join(' ') || 'N/A'}</div>
                  <div><b>Username:</b> {userDetail.username ? `@${userDetail.username}` : 'N/A'}</div>
                  <div><b>Status:</b> {userDetail.is_banned ? `Banned (${userDetail.ban_type})` : 'Active'}</div>
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '12.5px', marginBottom: '4px' }}>Listings ({userDetail.listings.length})</div>
                  {userDetail.listings.length === 0 ? (
                    <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>No listings</div>
                  ) : (
                    userDetail.listings.slice(0, 5).map((b) => (
                      <div key={b._id} style={{ fontSize: '11.5px', padding: '4px 0', borderBottom: '1px solid rgba(0,0,0,0.05)' }}>
                        {b.title} · <b>{b.status}</b>
                      </div>
                    ))
                  )}
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '12.5px', marginBottom: '4px' }}>Purchase Activity ({userDetail.purchase_requests.length})</div>
                  {userDetail.purchase_requests.length === 0 ? (
                    <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>No purchase requests</div>
                  ) : (
                    userDetail.purchase_requests.slice(0, 5).map((pr) => (
                      <div key={pr.id} style={{ fontSize: '11.5px', padding: '4px 0', borderBottom: '1px solid rgba(0,0,0,0.05)' }}>
                        Book {pr.book_id.slice(-6)} · <b>{pr.status}</b>
                      </div>
                    ))
                  )}
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '12.5px', marginBottom: '4px' }}>Reports ({userDetail.reports.length})</div>
                  {userDetail.reports.length === 0 ? (
                    <div style={{ fontSize: '11.5px', color: 'var(--tg-theme-hint-color)' }}>No reports</div>
                  ) : (
                    userDetail.reports.slice(0, 5).map((r) => (
                      <div key={r.id} style={{ fontSize: '11.5px', padding: '4px 0', borderBottom: '1px solid rgba(0,0,0,0.05)' }}>
                        [{r.status}] {r.reason_label} {r.description ? `- ${r.description}` : ''}
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Ban Confirmation Modal */}
      {banTarget && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.65)', zIndex: 140, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '16px' }}>
          <div style={{ backgroundColor: 'var(--tg-theme-bg-color)', borderRadius: '16px', padding: '18px', maxWidth: '340px', width: '100%', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <h3 style={{ fontSize: '15px', fontWeight: 'bold', color: '#ef4444' }}>Ban User #{banTarget.user_id}</h3>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                onClick={() => setBanType('temporary')}
                style={{
                  flex: 1,
                  padding: '8px',
                  borderRadius: '8px',
                  border: '1px solid rgba(0,0,0,0.1)',
                  backgroundColor: banType === 'temporary' ? 'var(--tg-theme-button-color)' : 'var(--tg-theme-secondary-bg-color)',
                  color: banType === 'temporary' ? 'var(--tg-theme-button-text-color)' : 'var(--tg-theme-text-color)',
                  fontSize: '12px',
                  fontWeight: 600,
                }}
              >
                Temporary
              </button>
              <button
                type="button"
                onClick={() => setBanType('permanent')}
                style={{
                  flex: 1,
                  padding: '8px',
                  borderRadius: '8px',
                  border: '1px solid rgba(0,0,0,0.1)',
                  backgroundColor: banType === 'permanent' ? '#ef4444' : 'var(--tg-theme-secondary-bg-color)',
                  color: banType === 'permanent' ? '#fff' : 'var(--tg-theme-text-color)',
                  fontSize: '12px',
                  fontWeight: 600,
                }}
              >
                Permanent
              </button>
            </div>
            {banType === 'temporary' && (
              <div>
                <label style={{ fontSize: '12px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>ကြာချိန် (နာရီ)</label>
                <select
                  value={banHours}
                  onChange={(e) => setBanHours(e.target.value)}
                  style={{ width: '100%', padding: '8px', borderRadius: '8px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', border: '1px solid rgba(0,0,0,0.1)' }}
                >
                  <option value="24">24 Hours (1 Day)</option>
                  <option value="72">72 Hours (3 Days)</option>
                  <option value="168">168 Hours (7 Days)</option>
                  <option value="720">720 Hours (30 Days)</option>
                </select>
              </div>
            )}
            <div>
              <label style={{ fontSize: '12px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>အကြောင်းရင်း (မဖြစ်မနေ) *</label>
              <textarea
                rows={3}
                value={banReason}
                onChange={(e) => setBanReason(e.target.value)}
                placeholder="Ban ပြုလုပ်ရသည့် အကြောင်းရင်း..."
                style={{ width: '100%', padding: '8px', borderRadius: '8px', backgroundColor: 'var(--tg-theme-secondary-bg-color)', color: 'var(--tg-theme-text-color)', border: '1px solid rgba(0,0,0,0.1)', resize: 'none' }}
              />
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button type="button" className="btn-secondary" style={{ flex: 1 }} onClick={() => setBanTarget(null)} disabled={banMutation.isPending}>
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1, backgroundColor: '#ef4444' }}
                disabled={banMutation.isPending || banReason.trim().length < 3}
                onClick={() => banMutation.mutate()}
              >
                {banMutation.isPending ? 'Saving...' : 'Confirm Ban'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
