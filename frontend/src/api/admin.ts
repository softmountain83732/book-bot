// frontend/src/api/admin.ts
import { apiClient } from './client';
import type { Book } from '../types';

export interface RecentActivityItem {
  id: string;
  event_type: string;
  actor_id?: number | null;
  actor_role: string;
  book_id?: string | null;
  details: Record<string, any>;
  created_at: string;
}

export interface AdminStats {
  total_users: number;
  active_users: number;
  banned_users: number;
  total_books: number;
  available_books: number;
  pending_books: number;
  pending_approval_books: number;
  sold_books: number;
  cancelled_books: number;
  delisted_books: number;
  rejected_books: number;
  total_purchase_requests: number;
  pending_requests: number;
  total_favorites: number;
  open_reports: number;
  under_review_reports: number;
  recent_activity: RecentActivityItem[];
}

export interface AdminUserItem {
  user_id: number;
  username?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  is_admin: boolean;
  is_banned: boolean;
  ban_type?: 'temporary' | 'permanent' | string | null;
  ban_reason?: string | null;
  ban_expires_at?: string | null;
  listings_count: number;
  purchases_count: number;
  reports_against_count: number;
  created_at?: string | null;
}

export interface AdminUsersPageResponse {
  items: AdminUserItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export interface AdminUserDetailResponse extends AdminUserItem {
  listings: Book[];
  purchase_requests: Array<{
    id: string;
    book_id: string;
    seller_id?: number;
    status: string;
    created_at: string;
  }>;
  reports: Array<{
    id: string;
    target_type: string;
    target_user_id?: number;
    reporter_id: number;
    book_title?: string;
    reason_label?: string;
    description?: string;
    status: string;
    created_at: string;
  }>;
}

export interface AdminBookDetailResponse {
  book: Book;
  seller_username?: string | null;
  seller_name?: string | null;
  purchase_requests: Array<{
    id: string;
    buyer_id?: number;
    buyer_username?: string | null;
    status: string;
    created_at: string;
  }>;
}

export interface PendingListingItem extends Book {
  seller_username?: string | null;
  seller_name?: string | null;
}

export interface PendingListingsPageResponse {
  items: PendingListingItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export interface ReportItem {
  id: string;
  target_type: string;
  target_user_id?: number | null;
  target_username?: string | null;
  book_id: string;
  book_title: string;
  reporter_id: number;
  reporter_username?: string | null;
  seller_id: number;
  category: string;
  reason: string;
  reason_label: string;
  description?: string | null;
  admin_notes?: string | null;
  status: string;
  resolved_by?: number | null;
  created_at: string;
  updated_at?: string | null;
}

export interface ReportsPageResponse {
  items: ReportItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export interface AdminPurchaseRequestItem {
  id: string;
  book_id: string;
  book_title: string;
  book_status?: string | null;
  buyer_id: number;
  buyer_username?: string | null;
  seller_id: number;
  seller_username?: string | null;
  status: string;
  created_at: string;
  updated_at?: string | null;
}

export interface AdminPurchaseRequestsPageResponse {
  items: AdminPurchaseRequestItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export interface AuditLogItem {
  id: string;
  event_type: string;
  actor_id?: number | null;
  actor_role: string;
  book_id?: string | null;
  purchase_request_id?: string | null;
  details: Record<string, any>;
  created_at: string;
}

export interface AuditLogsPageResponse {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

export async function fetchAdminStats(): Promise<AdminStats> {
  const response = await apiClient.get<AdminStats>('/admin/stats');
  return response.data;
}

export async function fetchAdminUsers(
  params: { status?: string; search?: string; page?: number; page_size?: number } = {}
): Promise<AdminUsersPageResponse> {
  const response = await apiClient.get<AdminUsersPageResponse>('/admin/users', { params });
  return response.data;
}

export async function fetchAdminUserDetail(userId: number): Promise<AdminUserDetailResponse> {
  const response = await apiClient.get<AdminUserDetailResponse>(`/admin/users/${userId}`);
  return response.data;
}

export async function banAdminUser(
  userId: number,
  payload: { reason: string; duration_hours?: number | null }
): Promise<{ success: boolean; message: string }> {
  const response = await apiClient.post(`/admin/users/${userId}/ban`, payload);
  return response.data;
}

export async function unbanAdminUser(
  userId: number,
  reason?: string
): Promise<{ success: boolean; message: string }> {
  const response = await apiClient.post(`/admin/users/${userId}/unban`, { reason });
  return response.data;
}

export async function fetchAdminBooks(
  status?: string,
  search?: string,
  page = 1,
  page_size = 20
): Promise<{ items: Book[]; total: number; page: number; page_size: number; has_next: boolean }> {
  const response = await apiClient.get('/admin/books', {
    params: { status: status && status !== 'all' ? status : undefined, search: search || undefined, page, page_size },
  });
  return response.data;
}

export async function fetchAdminBookDetail(bookId: string): Promise<AdminBookDetailResponse> {
  const response = await apiClient.get<AdminBookDetailResponse>(`/admin/books/${bookId}`);
  return response.data;
}

export async function moderateBook(
  bookId: string,
  action: 'hide' | 'unhide',
  reason?: string
): Promise<{ message: string }> {
  const response = await apiClient.post<{ message: string }>(`/admin/books/${bookId}/action`, { action, reason });
  return response.data;
}

export async function forceReopenBook(
  bookId: string,
  payload: { reason: string; release_active_request?: boolean }
): Promise<{ success: boolean; message: string; released_requests: number }> {
  const response = await apiClient.post(`/admin/books/${bookId}/reopen`, payload);
  return response.data;
}

export async function fetchPendingListings(
  params: { kind?: string; search?: string; page?: number; page_size?: number } = {}
): Promise<PendingListingsPageResponse> {
  const response = await apiClient.get<PendingListingsPageResponse>('/admin/pending-listings', { params });
  return response.data;
}

export async function approvePendingListing(bookId: string): Promise<{ success: boolean; message: string }> {
  const response = await apiClient.post(`/admin/pending-listings/${bookId}/approve`);
  return response.data;
}

export async function rejectPendingListing(
  bookId: string,
  reason: string
): Promise<{ success: boolean; message: string }> {
  const response = await apiClient.post(`/admin/pending-listings/${bookId}/reject`, { reason });
  return response.data;
}

export async function fetchAdminPurchaseRequests(
  params: { status?: string; search?: string; page?: number; page_size?: number } = {}
): Promise<AdminPurchaseRequestsPageResponse> {
  const response = await apiClient.get<AdminPurchaseRequestsPageResponse>('/admin/purchase-requests', { params });
  return response.data;
}

export async function fetchReports(
  params: { status?: string; category?: string; search?: string; page?: number; page_size?: number } = {}
): Promise<ReportsPageResponse> {
  const response = await apiClient.get<ReportsPageResponse>('/admin/reports', { params });
  return response.data;
}

export async function resolveReport(
  reportId: string,
  resolution: 'UnderReview' | 'Resolved' | 'Dismissed',
  admin_notes?: string
): Promise<{ message: string }> {
  const response = await apiClient.post<{ message: string }>(`/admin/reports/${reportId}/resolve`, {
    resolution,
    admin_notes,
  });
  return response.data;
}

export async function fetchAuditLogs(
  params: { event_type?: string; actor_id?: number; page?: number; page_size?: number } = {}
): Promise<AuditLogsPageResponse> {
  const response = await apiClient.get<AuditLogsPageResponse>('/admin/audit-logs', { params });
  return response.data;
}
