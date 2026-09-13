import api from "./client";

export const adminApi = {
  getVerificationRequests: (params?: {
    status?: string;
    search?: string;
    page?: number;
    limit?: number;
    from_date?: string;
    to_date?: string;
    school_id?: number;
    sap_no?: string;
    name?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.append("status", params.status);
    if (params?.search) qs.append("search", params.search);
    if (params?.page) qs.append("page", String(params.page));
    if (params?.limit) qs.append("limit", String(params.limit));
    if (params?.from_date) qs.append("from_date", params.from_date);
    if (params?.to_date) qs.append("to_date", params.to_date);
    if (params?.school_id) qs.append("school_id", String(params.school_id));
    if (params?.sap_no) qs.append("student_number", params.sap_no);
    if (params?.name) qs.append("name", params.name);
    const q = qs.toString();
    return api.get(`/admin/verification-requests${q ? `?${q}` : ""}`);
  },

  getVerificationRequest: (id: string) =>
    api.get(`/admin/verification-requests/${id}`),

  approveVerification: (id: string, formData?: FormData) => {
    if (formData) {
      return api.patch(`/admin/verification-requests/${id}/approve`, formData);
    }
    return api.patch(`/admin/verification-requests/${id}/approve`);
  },

  rejectVerification: (id: string, reason: string) =>
    api.patch(`/admin/verification-requests/${id}/reject`, {
      rejection_reason: reason,
    }),

  forwardForReview: (id: string, data: { admin_ids?: string[]; emails?: string[]; remark: string }) =>
    api.patch(`/admin/verification-requests/${id}/forward`, data),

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
    const res = await fetch(`${base}/admin/reports/export${q ? `?${q}` : ""}`, {
      credentials: "include",
    });
    if (!res.ok) throw new Error("Export failed");
    return res.blob();
  },

  // Agency management
  getAgencies: () => api.get("/admin/agencies"),

  getAgencyDetail: (id: string) => api.get(`/admin/agencies/${id}`),

  /** Fetch an agency's ID proof as a Blob (cookie auth). */
  fetchAgencyIdProof: async (agencyId: string, attachmentId: string): Promise<Blob> => {
    const base = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
    const res = await fetch(`${base}/admin/agencies/${agencyId}/id-proof/${attachmentId}`, {
      credentials: "include",
    });
    if (!res.ok) throw new Error("Could not open the ID proof");
    return res.blob();
  },

  updateAgency: (id: string, data: any) =>
    api.patch(`/admin/agencies/${id}/update`, data),

  /** Grant or revoke an agency's fee exemption (super admin only). */
  setAgencyFeeExemption: (id: string, feeExempt: boolean, reason: string) =>
    api.patch(`/admin/agencies/${id}/fee-exemption`, { fee_exempt: feeExempt, reason }),

  approveAgency: (id: string) =>
    api.patch(`/admin/agencies/${id}/approve`),

  rejectAgency: (id: string, remarks: string) =>
    api.patch(`/admin/agencies/${id}/reject`, { remarks }),

  deleteAgency: (agencyId: string) =>
    api.delete(`/admin/agencies/${agencyId}`),

  // Forwarded requests
  getForwardedRequests: () => api.get("/admin/forwarded-requests"),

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

  // Master data management (super admin)
  createSchool: (data: { code: string; full_name: string }) =>
    api.post("/master/admin/schools", data),
  updateSchool: (id: number, data: any) =>
    api.patch(`/master/admin/schools/${id}`, data),
  deleteSchool: (id: number) =>
    api.delete(`/master/admin/schools/${id}`),

  createCampus: (data: { name: string }) =>
    api.post("/master/admin/campuses", data),
  updateCampus: (id: number, data: any) =>
    api.patch(`/master/admin/campuses/${id}`, data),
  deleteCampus: (id: number) =>
    api.delete(`/master/admin/campuses/${id}`),

  createProgramme: (data: { name: string; school_id: number; campus_id?: number; campus_ids?: number[] }) =>
    api.post("/master/admin/programmes", data),
  updateProgramme: (id: number, data: any) =>
    api.patch(`/master/admin/programmes/${id}`, data),
  deleteProgramme: (id: number) =>
    api.delete(`/master/admin/programmes/${id}`),

  getFeeRulesAdmin: () => api.get("/master/admin/fee-rules"),
  createFeeRule: (data: any) => api.post("/master/admin/fee-rules", data),
  updateFeeRule: (id: number, data: any) =>
    api.patch(`/master/admin/fee-rules/${id}`, data),
  deleteFeeRule: (id: number) =>
    api.delete(`/master/admin/fee-rules/${id}`),

  // Update verification request
  updateVerificationRequest: (requestId: string, data: any) =>
    api.patch(`/admin/verification-requests/${requestId}/update`, data),

  // Analytics & Dashboard
  getDashboardAnalytics: (params?: { from_date?: string; to_date?: string }) => {
    const qs = new URLSearchParams();
    if (params?.from_date) qs.append("from_date", params.from_date);
    if (params?.to_date) qs.append("to_date", params.to_date);
    const q = qs.toString();
    return api.get(`/admin/analytics/dashboard${q ? `?${q}` : ""}`);
  },

  getPendingByDays: () => api.get("/admin/analytics/pending-by-days"),
};
