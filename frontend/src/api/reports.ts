// frontend/src/api/reports.ts
import { apiClient } from './client';

export type ReportTargetType = 'listing' | 'buyer' | 'seller' | 'user';

export interface SubmitReportPayload {
  target_type?: ReportTargetType;
  book_id?: string;
  target_user_id?: number;
  purchase_request_id?: string;
  category?: string;
  reason?: string;
  description?: string;
  notes?: string;
}

export interface SubmitReportResponse {
  success: boolean;
  report_id?: string;
  message: string;
}

export const REPORT_CATEGORIES: { key: string; label: string; targets?: ReportTargetType[] }[] = [
  { key: 'spam_buyer', label: 'Spam / သံသယဖြစ်ဖွယ် ဝယ်သူ (Spam Buyer)', targets: ['buyer', 'user'] },
  { key: 'suspicious_seller', label: 'သံသယဖြစ်ဖွယ် ရောင်းသူ (Suspicious Seller)', targets: ['seller', 'listing', 'user'] },
  { key: 'fake', label: 'သတင်းအချက်အလက် မမှန်ကန်ခြင်း / Fake Listing', targets: ['listing', 'seller'] },
  { key: 'scam', label: 'လိမ်လည်မှု ကြိုးပမ်းခြင်း (Scam Attempt)' },
  { key: 'harassment', label: 'နှောင့်ယှက်ခြင်း / မလျော်ကန်သော အပြုအမူ' },
  { key: 'wrong_major', label: 'မေဂျာ/ပညာသင်နှစ် မှားယွင်းနေခြင်း', targets: ['listing'] },
  { key: 'other', label: 'အခြား အကြောင်းရင်း (Other)' },
];

export const submitBookReport = async (payload: SubmitReportPayload): Promise<SubmitReportResponse> => {
  const normalized: SubmitReportPayload = {
    ...payload,
    category: payload.category || payload.reason,
    reason: payload.reason || payload.category,
    description: payload.description ?? payload.notes,
  };
  const { data } = await apiClient.post<SubmitReportResponse>('/reports', normalized);
  return data;
};
