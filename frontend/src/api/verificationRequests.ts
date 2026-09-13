import api from "./client";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

export const verificationApi = {
  create: (formData: FormData) => api.upload("/verification-requests", formData),

  createPublic: (formData: FormData) =>
    api.upload("/verification-requests/public", formData),

  getMine: (): Promise<{ requests: any[] }> =>
    api.get("/verification-requests/mine"),

  getById: (id: string) => api.get(`/verification-requests/${id}`),

  track: (trackingNumber: string, email: string, forwardToken?: string) => {
    let qs = `tracking_number=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`;
    if (forwardToken) qs += `&forward_token=${encodeURIComponent(forwardToken)}`;
    return api.get(`/verification-requests/track?${qs}`);
  },

  /** Download an attachment as a Blob (cookie auth, no token in URL). */
  downloadAttachment: async (requestId: string, attachmentId: string): Promise<Blob> => {
    const res = await fetch(`${API_BASE}/verification-requests/${requestId}/attachments/${attachmentId}`, {
      credentials: "include",
    });
    if (!res.ok) throw new Error("Failed to download file");
    return res.blob();
  },

  /** Fetch an attachment as a Blob using tracking credentials (public flow). */
  fetchAttachmentForTracking: async (
    requestId: string,
    attachmentId: string,
    trackingNumber: string,
    email: string,
    forwardToken?: string,
  ): Promise<Blob> => {
    const res = await fetch(
      verificationApi.getAttachmentUrlForTracking(requestId, attachmentId, trackingNumber, email, forwardToken),
    );
    if (!res.ok) throw new Error("Could not open this document");
    return res.blob();
  },

  /** Fetch the invoice as a Blob using tracking credentials (public flow). */
  fetchInvoiceForTracking: async (
    requestId: string,
    trackingNumber: string,
    email: string,
    forwardToken?: string,
  ): Promise<Blob> => {
    const res = await fetch(
      verificationApi.getInvoiceUrlForTracking(requestId, trackingNumber, email, forwardToken),
    );
    if (!res.ok) throw new Error("Could not open the invoice");
    return res.blob();
  },

  /** Build an attachment URL for the public tracking flow (no JWT, uses tracking creds). */
  getAttachmentUrlForTracking: (
    requestId: string,
    attachmentId: string,
    trackingNumber: string,
    email: string,
    forwardToken?: string,
  ): string => {
    let qs = `tracking_number=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`;
    if (forwardToken) qs += `&forward_token=${encodeURIComponent(forwardToken)}`;
    return `${API_BASE}/verification-requests/${requestId}/attachments/${attachmentId}?${qs}`;
  },

  /** Build an invoice URL for the public tracking flow (no JWT, uses tracking creds). */
  getInvoiceUrlForTracking: (requestId: string, trackingNumber: string, email: string, forwardToken?: string): string => {
    let qs = `tracking_number=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`;
    if (forwardToken) qs += `&forward_token=${encodeURIComponent(forwardToken)}`;
    return `${API_BASE}/verification-requests/${requestId}/invoice?${qs}`;
  },

  resubmit: (formData: FormData) => api.upload("/verification-requests/resubmit", formData),

  saveDraft: (formData: FormData) => api.upload("/verification-requests/draft", formData),

  getDrafts: (): Promise<{ drafts: any[] }> => api.get("/verification-requests/drafts"),

  updateDraft: (id: string, formData: FormData) => api.patch(`/verification-requests/${id}/draft`, formData),

  submitDraft: (id: string, formData: FormData) => api.patch(`/verification-requests/${id}/submit-draft`, formData),

  deleteDraft: (id: string) => api.delete(`/verification-requests/${id}/draft`),

  submitReviewerComment: (trackingNumber: string, email: string, comment: string, forwardToken?: string) => {
    const fd = new FormData();
    fd.append("tracking_number", trackingNumber);
    fd.append("email", email);
    fd.append("comment", comment);
    if (forwardToken) fd.append("forward_token", forwardToken);
    return api.upload("/verification-requests/reviewer-comment", fd);
  },

  /** Download invoice as a Blob (cookie auth, no token in URL). */
  downloadInvoice: async (requestId: string): Promise<Blob> => {
    const res = await fetch(`${API_BASE}/verification-requests/${requestId}/invoice`, {
      credentials: "include",
    });
    if (!res.ok) throw new Error("Failed to generate invoice");
    return res.blob();
  },
};
