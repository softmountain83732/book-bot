// frontend/src/components/ReportModal.tsx
import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Flag, X, CheckCircle, AlertTriangle } from 'lucide-react';
import { REPORT_CATEGORIES, submitBookReport, type ReportTargetType } from '../api/reports';
import { useTelegram } from '../hooks/useTelegram';

interface ReportModalProps {
  targetType: ReportTargetType;
  targetLabel: string;
  bookId?: string;
  targetUserId?: number;
  purchaseRequestId?: string;
  defaultCategory?: string;
  onClose: () => void;
}

export const ReportModal: React.FC<ReportModalProps> = ({
  targetType,
  targetLabel,
  bookId,
  targetUserId,
  purchaseRequestId,
  defaultCategory,
  onClose,
}) => {
  const { triggerHaptic, triggerSuccess } = useTelegram();

  const availableCategories = REPORT_CATEGORIES.filter(
    (c) => !c.targets || c.targets.includes(targetType)
  );
  const initialCat = defaultCategory || availableCategories[0]?.key || 'other';

  const [category, setCategory] = useState<string>(initialCat);
  const [description, setDescription] = useState<string>('');
  const [confirmStep, setConfirmStep] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const reportMutation = useMutation({
    mutationFn: () =>
      submitBookReport({
        target_type: targetType,
        book_id: bookId,
        target_user_id: targetUserId,
        purchase_request_id: purchaseRequestId,
        category,
        reason: category,
        description: description.trim() || undefined,
      }),
    onSuccess: (res) => {
      triggerSuccess();
      setErrorMsg(null);
      setSuccessMsg(res.message);
      setTimeout(() => {
        onClose();
      }, 1600);
    },
    onError: (err: any) => {
      triggerHaptic('heavy');
      setConfirmStep(false);
      setErrorMsg(err.response?.data?.detail || 'Report တင်၍ မရပါ။');
    },
  });

  const selectedLabel = availableCategories.find((c) => c.key === category)?.label || category;

  const handleContinue = () => {
    setErrorMsg(null);
    if (targetType !== 'listing' && !description.trim()) {
      setErrorMsg('ဖြစ်ပွားသည့် အကြောင်းအရာကို အနည်းငယ် ရေးသားပေးပါ။');
      return;
    }
    triggerHaptic('light');
    setConfirmStep(true);
  };

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        backgroundColor: 'rgba(0,0,0,0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 120,
        padding: '16px',
      }}
    >
      <div
        style={{
          backgroundColor: 'var(--tg-theme-bg-color)',
          borderRadius: '16px',
          padding: '18px',
          maxWidth: '360px',
          width: '100%',
          maxHeight: '90vh',
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3 style={{ fontSize: '16px', fontWeight: 'bold', display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Flag size={18} color="#ef4444" />
            {targetType === 'buyer' ? 'ဝယ်သူအား Report တင်မည်' : targetType === 'seller' ? 'ရောင်းသူအား Report တင်မည်' : 'Report တင်မည်'}
          </h3>
          <button
            type="button"
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--tg-theme-hint-color)' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Target Summary */}
        <div
          style={{
            padding: '8px 10px',
            borderRadius: '8px',
            backgroundColor: 'var(--tg-theme-secondary-bg-color)',
            fontSize: '12px',
          }}
        >
          <span style={{ color: 'var(--tg-theme-hint-color)' }}>Report ပြုလုပ်မည့် အရာ: </span>
          <strong style={{ wordBreak: 'break-word' }}>{targetLabel}</strong>
        </div>

        {errorMsg && (
          <div
            style={{
              padding: '8px 10px',
              borderRadius: '8px',
              backgroundColor: 'rgba(239,68,68,0.12)',
              color: '#ef4444',
              fontSize: '12px',
            }}
          >
            {errorMsg}
          </div>
        )}

        {successMsg ? (
          <div style={{ textAlign: 'center', padding: '16px 0', color: '#15803d' }}>
            <CheckCircle size={36} style={{ margin: '0 auto 8px' }} />
            <p style={{ fontWeight: 600, fontSize: '14px' }}>{successMsg}</p>
          </div>
        ) : confirmStep ? (
          <>
            <div
              style={{
                padding: '12px',
                borderRadius: '10px',
                border: '1px solid rgba(245,158,11,0.4)',
                backgroundColor: 'rgba(245,158,11,0.08)',
                display: 'flex',
                flexDirection: 'column',
                gap: '6px',
                fontSize: '12.5px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: 700, color: '#d97706' }}>
                <AlertTriangle size={16} />
                Report တင်ရန် အတည်ပြုပါ
              </div>
              <div>အမျိုးအစား: <b>{selectedLabel}</b></div>
              {description.trim() && (
                <div style={{ color: 'var(--tg-theme-hint-color)', wordBreak: 'break-word' }}>
                  အသေးစိတ်: {description.trim()}
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
              <button
                type="button"
                className="btn-secondary"
                style={{ flex: 1 }}
                onClick={() => setConfirmStep(false)}
                disabled={reportMutation.isPending}
              >
                ပြန်ပြင်မည်
              </button>
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1, backgroundColor: '#ef4444' }}
                onClick={() => reportMutation.mutate()}
                disabled={reportMutation.isPending}
              >
                {reportMutation.isPending ? 'ပို့နေပါသည်...' : 'အတည်ပြု ပို့မည်'}
              </button>
            </div>
          </>
        ) : (
          <>
            <div>
              <label style={{ fontSize: '12px', fontWeight: 600, display: 'block', marginBottom: '6px' }}>
                အကြောင်းရင်း ရွေးချယ်ပါ *
              </label>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                {availableCategories.map((c) => (
                  <label
                    key={c.key}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      padding: '8px 10px',
                      borderRadius: '8px',
                      backgroundColor:
                        category === c.key
                          ? 'rgba(59,130,246,0.12)'
                          : 'var(--tg-theme-secondary-bg-color)',
                      cursor: 'pointer',
                      fontSize: '12.5px',
                    }}
                  >
                    <input
                      type="radio"
                      name="reportCategory"
                      value={c.key}
                      checked={category === c.key}
                      onChange={(e) => setCategory(e.target.value)}
                    />
                    <span>{c.label}</span>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <label style={{ fontSize: '12px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>
                အသေးစိတ် ဖော်ပြချက် {targetType === 'listing' ? '(ရွေးချယ်နိုင်သည်)' : '*'}
              </label>
              <textarea
                rows={3}
                maxLength={1000}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="ဖြစ်ပွားသည့် အခြေအနေကို တိကျစွာ ရေးသားပေးပါ..."
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '8px',
                  border: '1px solid rgba(0,0,0,0.1)',
                  backgroundColor: 'var(--tg-theme-secondary-bg-color)',
                  color: 'var(--tg-theme-text-color)',
                  fontSize: '13px',
                  resize: 'none',
                  outline: 'none',
                }}
              />
              <div style={{ textAlign: 'right', fontSize: '11px', color: 'var(--tg-theme-hint-color)' }}>
                {description.length}/1000
              </div>
            </div>

            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                className="btn-secondary"
                style={{ flex: 1 }}
                onClick={onClose}
              >
                မလုပ်တော့ပါ
              </button>
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1, backgroundColor: '#ef4444' }}
                onClick={handleContinue}
              >
                ဆက်လက်မည်
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
