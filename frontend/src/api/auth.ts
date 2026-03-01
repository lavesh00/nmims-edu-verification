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
  }) =>
    api.post("/auth/agency/register", {
      legal_name: data.legalName,
      agency_type: data.agencyType,
      year_of_establishment: data.yearOfEstablishment,
      registration_license_number: data.registrationLicenseNumber,
      country_of_registration: data.countryOfRegistration,
      registered_address: data.registeredAddress,
      operational_address: data.operationalAddress,
      website_url: data.websiteUrl,
      gst_number: data.gstNumber,
      pan_number: data.panNumber,
      contact_first_name: data.contactFirstName,
      contact_last_name: data.contactLastName,
      contact_designation: data.contactDesignation,
      contact_email: data.contactEmail,
      contact_mobile: data.contactMobile,
      contact_alternate_phone: data.contactAlternatePhone,
      password: data.password,
    }),

  agencyLogin: (data: { email: string; password: string }) =>
    api.post("/auth/agency/login", data),

  getMe: () => api.get("/auth/me"),
};
