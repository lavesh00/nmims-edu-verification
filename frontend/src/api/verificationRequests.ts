import api from "./client";

export const verificationApi = {
  create: (formData: FormData) => api.upload("/verification-requests", formData),

  createPublic: (formData: FormData) =>
    api.upload("/verification-requests/public", formData),

  getMine: (): Promise<{ requests: any[] }> =>
    api.get("/verification-requests/mine"),

  getById: (id: string) => api.get(`/verification-requests/${id}`),

  track: (trackingNumber: string, email: string) =>
    api.get(
      `/verification-requests/track?tracking_number=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`
    ),

  getAttachmentUrl: (requestId: string, attachmentId: string): string => {
    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const token = localStorage.getItem("authToken");
    return `${base}/verification-requests/${requestId}/attachments/${attachmentId}${token ? `?token=${token}` : ""}`;
  },

  /** Build an attachment URL for the public tracking flow (no JWT). */
  getAttachmentUrlForTracking: (
    requestId: string,
    attachmentId: string,
    trackingNumber: string,
    email: string,
  ): string => {
    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const qs = `tracking_number=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`;
    return `${base}/verification-requests/${requestId}/attachments/${attachmentId}?${qs}`;
  },

  /** Get invoice URL for a verification request (opens in new tab). */
  getInvoiceUrl: (requestId: string): string => {
    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const token = localStorage.getItem("authToken");
    return `${base}/verification-requests/${requestId}/invoice${token ? `?token=${token}` : ""}`;
  },

  resubmit: (formData: FormData) => api.upload("/verification-requests/resubmit", formData),

  saveDraft: (formData: FormData) => api.upload("/verification-requests/draft", formData),

  getDrafts: (): Promise<{ drafts: any[] }> => api.get("/verification-requests/drafts"),

  updateDraft: (id: string, formData: FormData) => api.patch(`/verification-requests/${id}/draft`, formData),

  submitDraft: (id: string, formData: FormData) => api.patch(`/verification-requests/${id}/submit-draft`, formData),

  deleteDraft: (id: string) => api.delete(`/verification-requests/${id}/draft`),

  submitReviewerComment: (trackingNumber: string, email: string, comment: string) => {
    const fd = new FormData();
    fd.append("tracking_number", trackingNumber);
    fd.append("email", email);
    fd.append("comment", comment);
    return api.upload("/verification-requests/reviewer-comment", fd);
  },

  /** Fetch invoice HTML as blob for download/print. */
  downloadInvoice: async (requestId: string): Promise<Blob> => {
    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const token = localStorage.getItem("authToken");
    const res = await fetch(`${base}/verification-requests/${requestId}/invoice`, {
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    if (!res.ok) throw new Error("Failed to generate invoice");
    return res.blob();
  },
};
