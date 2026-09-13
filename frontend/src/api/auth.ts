import api from "./client";

export const authApi = {
  signup: (data: {
    firstName: string;
    lastName: string;
    email: string;
    phone: string;
    password: string;
  }) =>
    api.post("/auth/signup", {
      first_name: data.firstName,
      last_name: data.lastName,
      email: data.email,
      phone: data.phone,
      password: data.password,
    }),

  login: (data: { email: string; password: string }) =>
    api.post("/auth/login", data),

  adminLogin: (data: { username: string; password: string }) =>
    api.post("/auth/admin/login", data),

  agencyRegister: (data: {
    legalName: string;
    agencyType?: string;
    yearOfEstablishment?: number;
    registrationLicenseNumber?: string;
    countryOfRegistration?: string;
    registeredAddress?: string;
    operationalAddress?: string;
    websiteUrl?: string;
    gstNumber?: string;
    panNumber?: string;
    contactFirstName: string;
    contactLastName: string;
    contactDesignation?: string;
    contactEmail: string;
    contactMobile: string;
    contactAlternatePhone?: string;
    password: string;
    idProof?: File;
  }) => {
    const formData = new FormData();
    formData.append("legal_name", data.legalName);
    if (data.agencyType) formData.append("agency_type", data.agencyType);
    if (data.yearOfEstablishment) formData.append("year_of_establishment", String(data.yearOfEstablishment));
    if (data.registrationLicenseNumber) formData.append("registration_license_number", data.registrationLicenseNumber);
    if (data.countryOfRegistration) formData.append("country_of_registration", data.countryOfRegistration);
    if (data.registeredAddress) formData.append("registered_address", data.registeredAddress);
    if (data.operationalAddress) formData.append("operational_address", data.operationalAddress);
    if (data.websiteUrl) formData.append("website_url", data.websiteUrl);
    if (data.gstNumber) formData.append("gst_number", data.gstNumber);
    if (data.panNumber) formData.append("pan_number", data.panNumber);
    formData.append("contact_first_name", data.contactFirstName);
    formData.append("contact_last_name", data.contactLastName);
    if (data.contactDesignation) formData.append("contact_designation", data.contactDesignation);
    formData.append("contact_email", data.contactEmail);
    formData.append("contact_mobile", data.contactMobile);
    if (data.contactAlternatePhone) formData.append("contact_alternate_phone", data.contactAlternatePhone);
    formData.append("password", data.password);
    if (data.idProof) formData.append("id_proof", data.idProof);

    return api.post("/auth/agency/register", formData);
  },

  agencyLogin: (data: { email: string; password: string }) =>
    api.post("/auth/agency/login", data),

  /** Who is signed in. Carries no personal data — runs on every page load. */
  getMe: () => api.get("/auth/me"),

  /** The signed-in agency's full registration profile, fetched on demand. */
  getAgencyProfile: () => api.get("/auth/agency/profile"),

  logout: () => api.post("/auth/logout"),

  forgotPassword: (email: string) =>
    api.post("/auth/forgot-password", { email }),

  resetPassword: (token: string, new_password: string) =>
    api.post("/auth/reset-password", { token, new_password }),
};
