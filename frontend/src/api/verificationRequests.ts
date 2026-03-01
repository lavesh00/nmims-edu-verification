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
    return `${base}/verification-requests/${requestId}/attachments/${attachmentId}`;
  },
};
