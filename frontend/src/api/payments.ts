import api from "./client";

export const paymentApi = {
  /** Create GQ payment order for agency-submitted requests (auth required). */
  initiate: (data: { verificationId: string }) =>
    api.post<{ payment_id: string; redirect_url: string; reference_id: string }>(
      "/payments/initiate",
      { verification_id: data.verificationId }
    ),

  /** Create GQ payment order for anonymous student submissions. */
  initiatePublic: (data: { verificationId: string }) =>
    api.post<{ payment_id: string; redirect_url: string; reference_id: string }>(
      "/payments/initiate-public",
      { verification_id: data.verificationId }
    ),

  /** Check payment status after redirect (uses ref + vid from URL params). */
  verifyStatus: (ref: string, vid: string) =>
    api.get(`/payments/verify-status?ref=${encodeURIComponent(ref)}&vid=${encodeURIComponent(vid)}`),

  /** Resolve payment by GQ application code (mihpayid) from GQ redirect URL. */
  resolveGq: (mihpayid: string, vid?: string) =>
    api.get(`/payments/resolve-gq?mihpayid=${encodeURIComponent(mihpayid)}${vid ? `&vid=${encodeURIComponent(vid)}` : ""}`),

  /** Poll GQ Status API directly (fallback). */
  checkStatus: (verificationId: string) =>
    api.get(`/payments/check-status/${verificationId}`),

  /** Get payment history for a verification request. */
  getHistory: (verificationId: string) =>
    api.get(`/payments/history/${verificationId}`),

  /** Get latest payment info (auth required, backward compat). */
  getByVerificationId: (verificationId: string) =>
    api.get(`/payments/${verificationId}`),
};
