import { useState, useEffect } from "react";
import { useNavigate, Link } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const agencyTypes = [
  "Background Verification Company",
  "Recruitment Agency",
  "HR Consulting Firm",
  "Government Body",
  "Educational Institution",
  "Corporate Employer",
  "Legal / Compliance Firm",
  "Other",
];

const countries = [
  "India",
  "United States",
  "United Kingdom",
  "Canada",
  "Australia",
  "Singapore",
  "UAE",
  "Other",
];

const ThirdPartyRegisterPage = () => {
  const navigate = useNavigate();
  const { agencyRegister, user, isAuthenticated, isLoading: authLoading } = useAuth();
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  // Redirect if already logged in
  useEffect(() => {
    if (authLoading) return;
    if (isAuthenticated && user) {
      if (user.userType === "agency") navigate("/third-party/dashboard", { replace: true });
      else if (user.userType === "admin") navigate("/admin/dashboard", { replace: true });
      else navigate("/", { replace: true });
    }
  }, [isAuthenticated, user, authLoading, navigate]);

  const [formData, setFormData] = useState({
    legalName: "",
    agencyType: "",
    yearOfEstablishment: "",
    registrationLicenseNumber: "",
    countryOfRegistration: "",
    registeredAddress: "",
    operationalAddress: "",
    websiteUrl: "",
    gstNumber: "",
    panNumber: "",
    idProof: null as File | null,
    contactFirstName: "",
    contactLastName: "",
    contactDesignation: "",
    contactEmail: "",
    contactMobile: "",
    contactAlternatePhone: "",
    password: "",
    confirmPassword: "",
    agreeTerms: false,
  });

  const handleInputChange = (field: string, value: string | boolean) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (formData.password !== formData.confirmPassword) {
      toast({
        title: "Error",
        description: "Passwords do not match",
        variant: "destructive",
      });
      return;
    }
    if (!formData.agreeTerms) {
      toast({
        title: "Error",
        description: "Please agree to Terms & Conditions",
        variant: "destructive",
      });
      return;
    }
    if (!formData.legalName || !formData.contactFirstName || !formData.contactLastName || !formData.contactEmail || !formData.contactMobile || !formData.password) {
      toast({
        title: "Error",
        description: "Please fill all mandatory fields",
        variant: "destructive",
      });
      return;
    }
    if (!formData.idProof) {
      toast({
        title: "Error",
        description: "Please upload an ID proof document",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      await agencyRegister({
        legalName: formData.legalName,
        agencyType: formData.agencyType || undefined,
        yearOfEstablishment: formData.yearOfEstablishment ? Number(formData.yearOfEstablishment) : undefined,
        registrationLicenseNumber: formData.registrationLicenseNumber || undefined,
        countryOfRegistration: formData.countryOfRegistration || undefined,
        registeredAddress: formData.registeredAddress || undefined,
        operationalAddress: formData.operationalAddress || undefined,
        websiteUrl: formData.websiteUrl || undefined,
        gstNumber: formData.gstNumber || undefined,
        panNumber: formData.panNumber || undefined,
        contactFirstName: formData.contactFirstName,
        contactLastName: formData.contactLastName,
        contactDesignation: formData.contactDesignation || undefined,
        contactEmail: formData.contactEmail,
        contactMobile: formData.contactMobile,
        contactAlternatePhone: formData.contactAlternatePhone || undefined,
        password: formData.password,
        idProof: formData.idProof || undefined,
      });

      toast({
        title: "Registration Submitted",
        description: "Your registration is pending admin approval. You will be notified once approved.",
      });

      navigate("/third-party/login");
    } catch (err: any) {
      toast({
        title: "Registration Failed",
        description: err.message || "Something went wrong. Please try again.",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />

      <main className="flex-1 max-w-2xl mx-auto w-full px-6 py-8">
        <h2 className="page-title">Third Party Registration</h2>

        <form onSubmit={handleSubmit} className="form-section">
          {/* Agency Information */}
          <h3 className="font-semibold mb-4 text-base">Agency Information</h3>
          <div className="grid md:grid-cols-2 gap-4 mb-6">
            <div className="md:col-span-2">
              <label className="form-label">Agency Legal Name *</label>
              <input
                type="text"
                className="form-input"
                value={formData.legalName}
                onChange={(e) => handleInputChange("legalName", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="form-label">Type of Agency</label>
              <select
                className="form-select"
                value={formData.agencyType}
                onChange={(e) => handleInputChange("agencyType", e.target.value)}
              >
                <option value="">Select</option>
                {agencyTypes.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label">Year of Establishment</label>
              <input
                type="number"
                className="form-input"
                value={formData.yearOfEstablishment}
                onChange={(e) => handleInputChange("yearOfEstablishment", e.target.value)}
                placeholder="e.g. 2010"
                min="1900"
                max={new Date().getFullYear()}
              />
            </div>
            <div>
              <label className="form-label">Registration / License Number</label>
              <input
                type="text"
                className="form-input"
                value={formData.registrationLicenseNumber}
                onChange={(e) => handleInputChange("registrationLicenseNumber", e.target.value)}
              />
            </div>
            <div>
              <label className="form-label">Country of Registration</label>
              <select
                className="form-select"
                value={formData.countryOfRegistration}
                onChange={(e) => handleInputChange("countryOfRegistration", e.target.value)}
              >
                <option value="">Select</option>
                {countries.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <label className="form-label">Registered Address</label>
              <textarea
                className="form-input"
                value={formData.registeredAddress}
                onChange={(e) => handleInputChange("registeredAddress", e.target.value)}
                rows={2}
              />
            </div>
            <div className="md:col-span-2">
              <label className="form-label">Operational Address</label>
              <textarea
                className="form-input"
                value={formData.operationalAddress}
                onChange={(e) => handleInputChange("operationalAddress", e.target.value)}
                rows={2}
              />
            </div>
            <div>
              <label className="form-label">Website URL</label>
              <input
                type="url"
                className="form-input"
                value={formData.websiteUrl}
                onChange={(e) => handleInputChange("websiteUrl", e.target.value)}
                placeholder="https://www.example.com"
              />
            </div>
            <div>
              <label className="form-label">GST Number</label>
              <input
                type="text"
                className="form-input"
                value={formData.gstNumber}
                onChange={(e) => handleInputChange("gstNumber", e.target.value)}
                placeholder="22AAAAA0000A1Z5"
              />
            </div>
            <div>
              <label className="form-label">PAN Number</label>
              <input
                type="text"
                className="form-input"
                value={formData.panNumber}
                onChange={(e) => handleInputChange("panNumber", e.target.value)}
                placeholder="AAAAA0000A"
              />
            </div>
          </div>

          {/* Identity Proof */}
          <h3 className="font-semibold mb-4 text-base">Identity Proof</h3>
          <div className="grid md:grid-cols-2 gap-4 mb-6">
            <div className="md:col-span-2">
              <label className="form-label">Upload ID Proof <span className="text-red-500">*</span></label>
              <input
                type="file"
                className="form-input"
                accept=".pdf,.jpg,.jpeg,.png"
                required
                onChange={(e) => {
                  const file = e.target.files?.[0] || null;
                  setFormData(prev => ({ ...prev, idProof: file }));
                }}
              />
              <p className="text-xs text-muted-foreground mt-1">
                Accepted formats: PDF, JPG, JPEG, PNG. This document is mandatory.
              </p>
            </div>
          </div>

          {/* Contact Person Information */}
          <h3 className="font-semibold mb-4 text-base">Contact Person Details</h3>
          <div className="grid md:grid-cols-2 gap-4 mb-6">
            <div>
              <label className="form-label">Full Name (First) *</label>
              <input
                type="text"
                className="form-input"
                value={formData.contactFirstName}
                onChange={(e) => handleInputChange("contactFirstName", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="form-label">Full Name (Last) *</label>
              <input
                type="text"
                className="form-input"
                value={formData.contactLastName}
                onChange={(e) => handleInputChange("contactLastName", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="form-label">Designation</label>
              <input
                type="text"
                className="form-input"
                value={formData.contactDesignation}
                onChange={(e) => handleInputChange("contactDesignation", e.target.value)}
                placeholder="e.g. Manager, Director"
              />
            </div>
            <div>
              <label className="form-label">Email (Login ID) *</label>
              <input
                type="email"
                className="form-input"
                value={formData.contactEmail}
                onChange={(e) => handleInputChange("contactEmail", e.target.value)}
                placeholder="company@example.com"
                required
              />
            </div>
            <div>
              <label className="form-label">Mobile Number *</label>
              <input
                type="tel"
                className="form-input"
                value={formData.contactMobile}
                onChange={(e) => handleInputChange("contactMobile", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="form-label">Alternate Phone</label>
              <input
                type="tel"
                className="form-input"
                value={formData.contactAlternatePhone}
                onChange={(e) => handleInputChange("contactAlternatePhone", e.target.value)}
              />
            </div>
          </div>

          {/* Password */}
          <h3 className="font-semibold mb-4 text-base">Set Password</h3>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="form-label">Password *</label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  className="form-input pr-10"
                  value={formData.password}
                  onChange={(e) => handleInputChange("password", e.target.value)}
                  required
                />
                <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-700" onClick={() => setShowPassword(!showPassword)} tabIndex={-1}>
                  {showPassword ? (
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
                  ) : (
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                  )}
                </button>
              </div>
            </div>
            <div>
              <label className="form-label">Confirm Password *</label>
              <div className="relative">
                <input
                  type={showConfirmPassword ? "text" : "password"}
                  className="form-input pr-10"
                  value={formData.confirmPassword}
                  onChange={(e) => handleInputChange("confirmPassword", e.target.value)}
                  required
                />
                <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-700" onClick={() => setShowConfirmPassword(!showConfirmPassword)} tabIndex={-1}>
                  {showConfirmPassword ? (
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
                  ) : (
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                  )}
                </button>
              </div>
            </div>
          </div>

          <div className="mt-4">
            <div className="flex items-center gap-2">
              <input
                id="agreeTerms"
                type="checkbox"
                className="cursor-pointer"
                checked={formData.agreeTerms}
                onChange={(e) => handleInputChange("agreeTerms", e.target.checked)}
              />
              <label htmlFor="agreeTerms" className="text-sm cursor-pointer">
                I agree to the
              </label>
              {/* New tab, so a half-filled registration form is not lost. */}
              <Link to="/terms" target="_blank" rel="noopener noreferrer" className="text-sm text-primary underline hover:no-underline">
                Terms &amp; Conditions
              </Link>
            </div>
          </div>

          <div className="mt-4 p-3 bg-muted border border-border text-sm text-muted-foreground">
            Note: Your registration will be reviewed by the university admin. You will not be able to login until your registration is approved.
          </div>

          <div className="mt-6 flex gap-4">
            <button type="submit" className="btn-primary" disabled={loading}>
              {loading ? "Submitting..." : "Register"}
            </button>
            <Link to="/third-party/login" className="btn-secondary">
              Back to Login
            </Link>
          </div>
        </form>
      </main>

      <PortalFooter />
    </div>
  );
};

export default ThirdPartyRegisterPage;
