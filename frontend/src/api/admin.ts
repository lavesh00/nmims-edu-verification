import api from "./client";

export const adminApi = {
  getVerificationRequests: (params?: {
    status?: string;
    search?: string;
    page?: number;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.append("status", params.status);
    if (params?.search) qs.append("search", params.search);
    if (params?.page) qs.append("page", String(params.page));
    if (params?.limit) qs.append("limit", String(params.limit));
    const q = qs.toString();
    return api.get(`/admin/verification-requests${q ? `?${q}` : ""}`);
  },

  getVerificationRequest: (id: string) =>
    api.get(`/admin/verification-requests/${id}`),

  approvePayment: (id: string) =>
    api.patch(`/admin/verification-requests/${id}/approve-payment`),

  rejectPayment: (id: string) =>
    api.patch(`/admin/verification-requests/${id}/reject-payment`),

  approveVerification: (id: string) =>
    api.patch(`/admin/verification-requests/${id}/approve`),

  rejectVerification: (id: string, reason: string) =>
    api.patch(`/admin/verification-requests/${id}/reject`, {
      rejection_reason: reason,
    }),

  forwardForReview: (id: string, emails: string[]) =>
    api.patch(`/admin/verification-requests/${id}/forward`, { emails }),

  uploadDocument: (id: string, formData: FormData) =>
    api.upload(`/admin/verification-requests/${id}/upload-document`, formData),

  getReports: (params?: {
    status?: string;
    fromDate?: string;
    toDate?: string;
    schoolId?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.append("status", params.status);
    if (params?.fromDate) qs.append("from_date", params.fromDate);
    if (params?.toDate) qs.append("to_date", params.toDate);
    if (params?.schoolId) qs.append("school_id", String(params.schoolId));
    const q = qs.toString();
    return api.get(`/admin/reports${q ? `?${q}` : ""}`);
  },

  exportReports: async (params?: {
    status?: string;
    fromDate?: string;
    toDate?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.append("status", params.status);
    if (params?.fromDate) qs.append("from_date", params.fromDate);
    if (params?.toDate) qs.append("to_date", params.toDate);
    const q = qs.toString();

    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const token = localStorage.getItem("authToken");
    const res = await fetch(`${base}/admin/reports/export${q ? `?${q}` : ""}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Export failed");
    return res.blob();
  },

  getAgencies: () => api.get("/admin/agencies"),

  approveAgency: (id: string) =>
    api.patch(`/admin/agencies/${id}/approve`),

  rejectAgency: (id: string, remarks: string) =>
    api.patch(`/admin/agencies/${id}/reject`, { remarks }),

  deleteAgency: (agencyId: string) =>
    api.delete(`/admin/agencies/${agencyId}`),

  // Admin management
  getAdmins: () => api.get("/admin/admins"),

  createAdmin: (data: {
    username: string;
    password: string;
    full_name: string;
    email: string;
    role: string;
  }) => api.post("/admin/admins", data),

  deleteAdmin: (adminId: string) =>
    api.delete(`/admin/admins/${adminId}`),

  // User management
  getUsers: () => api.get("/admin/users"),

  deleteUser: (userId: string) =>
    api.delete(`/admin/users/${userId}`),

  // Update verification request
  updateVerificationRequest: (requestId: string, data: any) =>
    api.patch(`/admin/verification-requests/${requestId}/update`, data),
};
