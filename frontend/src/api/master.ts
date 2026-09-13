import api from "./client";

export interface School {
  id: number;
  code: string;
  fullName: string;
}

export interface Campus {
  id: number;
  name: string;
}

export interface Programme {
  id: number;
  name: string;
  schoolId: number;
  campusId: number;
}

export interface FeeCalculation {
  base_amount: number;
  gst_amount: number;
  amount_payable: number;
}

export const masterApi = {
  getSchools: (): Promise<{ schools: School[] }> => api.get("/master/schools"),

  getCampuses: (schoolId?: number): Promise<{ campuses: Campus[] }> =>
    api.get(`/master/campuses${schoolId ? `?school_id=${schoolId}` : ""}`),

  getProgrammes: (
    schoolId?: number,
    campusId?: number
  ): Promise<{ programmes: Programme[] }> => {
    const params = new URLSearchParams();
    if (schoolId) params.append("school_id", String(schoolId));
    if (campusId) params.append("campus_id", String(campusId));
    const qs = params.toString();
    return api.get(`/master/programmes${qs ? `?${qs}` : ""}`);
  },

  getFeeRules: () => api.get("/master/fee-rules"),

  calculateFee: (
    yearOfPassing: string,
    requestType: string,
    requesterType: "student" | "agency" = "student"
  ): Promise<FeeCalculation> =>
    api.get(
      `/master/calculate-fee?year_of_passing=${encodeURIComponent(yearOfPassing)}&request_type=${encodeURIComponent(requestType)}&requester_type=${encodeURIComponent(requesterType)}`
    ),
};
