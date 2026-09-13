import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { masterApi } from "@/api/master";
import { verificationApi } from "@/api/verificationRequests";
import { paymentApi } from "@/api/payments";
import type { School, Campus, Programme, FeeCalculation } from "@/api/master";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const years = Array.from({ length: 30 }, (_, i) => new Date().getFullYear() - i);

const ThirdPartyApplyPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { logout, user } = useAuth();
  // The server decides fee exemption from an admin-granted flag, never from the
  // self-declared agency type. Mirror that here so the fee shown matches what
  // the server will actually charge.
  const isFeeExempt = !!user?.feeExempt;

  const [recordType, setRecordType] = useState<"new" | "old" | null>(null);
  const [feeType, setFeeType] = useState<"regular" | "urgent">("regular");
  const [submitting, setSubmitting] = useState(false);
  const [savingDraft, setSavingDraft] = useState(false);
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [createdRequestId, setCreatedRequestId] = useState<string | null>(null);
  const [draftRestored, setDraftRestored] = useState(false);
  const [draftId, setDraftId] = useState<string | null>(null);
  const [draftAttachments, setDraftAttachments] = useState<{ fileCategory: string; originalName: string }[]>([]);

  // Master data
  const [schools, setSchools] = useState<School[]>([]);
  const [campuses, setCampuses] = useState<Campus[]>([]);
  const [programmes, setProgrammes] = useState<Programme[]>([]);
  const [loadingMaster, setLoadingMaster] = useState(false);

  // Fee calculation
  const [feeData, setFeeData] = useState<FeeCalculation>({
    base_amount: 0,
    gst_amount: 0,
    amount_payable: 0,
  });

  // File state
  const [degreeCertFile, setDegreeCertFile] = useState<File | null>(null);
  const [marksheetFile, setMarksheetFile] = useState<File | null>(null);

  const [formData, setFormData] = useState({
    firstName: "",
    lastName: "",
    studentNumber: "",
    programmeId: "",
    schoolId: "",
    campusId: "",
    yearOfPassing: "",
    cgpa: "",
    stream: "",
    semester: "",
    contactNumber: "",
    receiverEmail: "",
  });

  // Load schools on mount
  useEffect(() => {
    const loadSchools = async () => {
      try {
        const res = await masterApi.getSchools();
        setSchools(res.schools || []);
      } catch (err: any) {
        toast({
          title: "Error",
          description: err.message || "Failed to load schools",
          variant: "destructive",
        });
      }
    };
    loadSchools();
  }, []);

  // Load campuses when school changes
  useEffect(() => {
    if (!formData.schoolId) {
      setCampuses([]);
      return;
    }
    const loadCampuses = async () => {
      setLoadingMaster(true);
      try {
        const res = await masterApi.getCampuses(Number(formData.schoolId));
        setCampuses(res.campuses || []);
      } catch (err: any) {
        toast({
          title: "Error",
          description: err.message || "Failed to load campuses",
          variant: "destructive",
        });
      } finally {
        setLoadingMaster(false);
      }
    };
    loadCampuses();
  }, [formData.schoolId]);

  // Load programmes when school or campus changes
  useEffect(() => {
    if (!formData.schoolId) {
      setProgrammes([]);
      return;
    }
    const loadProgrammes = async () => {
      setLoadingMaster(true);
      try {
        const res = await masterApi.getProgrammes(
          Number(formData.schoolId),
          formData.campusId ? Number(formData.campusId) : undefined
        );
        setProgrammes(res.programmes || []);
      } catch (err: any) {
        toast({
          title: "Error",
          description: err.message || "Failed to load programmes",
          variant: "destructive",
        });
      } finally {
        setLoadingMaster(false);
      }
    };
    loadProgrammes();
  }, [formData.schoolId, formData.campusId]);

  // Calculate fee when year or fee type changes
  useEffect(() => {
    if (isFeeExempt) {
      setFeeData({ base_amount: 0, gst_amount: 0, amount_payable: 0 });
      return;
    }
    if (!formData.yearOfPassing) {
      setFeeData({ base_amount: 0, gst_amount: 0, amount_payable: 0 });
      return;
    }
    const calcFee = async () => {
      try {
        const requestType = feeType === "urgent" ? "urgent" : "regular";
        const res = await masterApi.calculateFee(formData.yearOfPassing, requestType, "agency");
        setFeeData(res);
      } catch (err: any) {
        toast({
          title: "Error",
          description: err.message || "Failed to calculate fee",
          variant: "destructive",
        });
      }
    };
    calcFee();
  }, [formData.yearOfPassing, feeType, isFeeExempt]);

  const handleChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    // Reset dependent fields
    if (field === "schoolId") {
      setFormData((prev) => ({ ...prev, [field]: value, campusId: "", programmeId: "" }));
    } else if (field === "campusId") {
      setFormData((prev) => ({ ...prev, [field]: value, programmeId: "" }));
    }
    // Auto-select record type based on year
    if (field === "yearOfPassing" && value) {
      const year = Number(value);
      setRecordType(year < 2014 ? "old" : "new");
    }
  };

  const handleProceedPayment = () => {
    if (
      !formData.firstName ||
      !formData.lastName ||
      !formData.studentNumber ||
      !formData.programmeId ||
      !formData.schoolId ||
      !formData.yearOfPassing ||
      !formData.contactNumber ||
      !formData.receiverEmail
    ) {
      toast({
        title: "Missing Information",
        description: "Please fill all mandatory fields.",
        variant: "destructive",
      });
      return;
    }

    const hasExistingDocs = draftAttachments.length > 0;
    const hasNewDocs = !!(degreeCertFile || marksheetFile);
    if (!hasExistingDocs && !hasNewDocs) {
      toast({
        title: "Documents Required",
        description: "Please upload at least one document (Degree Certificate or Marksheet) before proceeding.",
        variant: "destructive",
      });
      return;
    }

    setShowPaymentModal(true);
  };

  const handlePaymentSuccess = async () => {
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("first_name", formData.firstName);
      fd.append("last_name", formData.lastName);
      fd.append("student_number", formData.studentNumber);
      fd.append("programme_id", formData.programmeId);
      fd.append("school_id", formData.schoolId);
      if (formData.campusId) fd.append("campus_id", formData.campusId);
      fd.append("year_of_passing", formData.yearOfPassing);
      if (formData.cgpa) fd.append("cgpa", formData.cgpa);
      if (formData.stream) fd.append("stream", formData.stream);
      if (formData.semester) fd.append("semester", formData.semester);
      fd.append("contact_number", formData.contactNumber);
      fd.append("receiver_email", formData.receiverEmail);
      fd.append("request_type", feeType === "urgent" ? "Urgent" : "Regular");
      if (degreeCertFile) fd.append("degree_certificate", degreeCertFile);
      if (marksheetFile) fd.append("marksheet", marksheetFile);

      let verificationId: string;
      if (draftId) {
        // Convert existing draft → PENDING_PAYMENT (preserves tracking number + existing docs)
        const submitRes = await verificationApi.submitDraft(draftId, fd);
        verificationId = submitRes.id;
      } else {
        fd.append("requester_type", "third_party");
        const createRes = await verificationApi.create(fd);
        verificationId = createRes.id || createRes.verificationId;
      }
      setCreatedRequestId(verificationId);

      const paymentRes = await paymentApi.initiate({ verificationId });

      toast({
        title: "Redirecting to Payment",
        description: "You will be redirected to the payment gateway...",
      });

      sessionStorage.setItem("submittedRequestId", verificationId);
      if (formData.receiverEmail) sessionStorage.setItem("trackingEmail", formData.receiverEmail);
      localStorage.removeItem("thirdPartyDraft");
      window.location.href = paymentRes.redirect_url;
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message || "Failed to submit verification request",
        variant: "destructive",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveDraft = async () => {
    setSavingDraft(true);
    try {
      const fd = new FormData();
      fd.append("first_name", formData.firstName);
      fd.append("last_name", formData.lastName);
      fd.append("student_number", formData.studentNumber);
      if (formData.schoolId) fd.append("school_id", formData.schoolId);
      if (formData.campusId) fd.append("campus_id", formData.campusId);
      if (formData.programmeId) fd.append("programme_id", formData.programmeId);
      if (formData.yearOfPassing) fd.append("year_of_passing", formData.yearOfPassing);
      if (formData.cgpa) fd.append("cgpa", formData.cgpa);
      if (formData.stream) fd.append("stream", formData.stream);
      if (formData.semester) fd.append("semester", formData.semester);
      if (formData.contactNumber) fd.append("contact_number", formData.contactNumber);
      if (formData.receiverEmail) fd.append("receiver_email", formData.receiverEmail);
      fd.append("request_type", feeType === "urgent" ? "Urgent" : "Regular");
      if (degreeCertFile) fd.append("degree_certificate", degreeCertFile);
      if (marksheetFile) fd.append("marksheet", marksheetFile);

      let res: any;
      if (draftId) {
        res = await verificationApi.updateDraft(draftId, fd);
        toast({ title: "Draft Updated", description: "Your changes have been saved." });
      } else {
        res = await verificationApi.saveDraft(fd);
        setDraftId(res.id);
        localStorage.removeItem("thirdPartyDraft");
        toast({ title: "Draft Saved", description: "Draft saved. You can resume it from your dashboard." });
      }
    } catch (err: any) {
      toast({ title: "Save Failed", description: err.message || "Could not save draft", variant: "destructive" });
    } finally {
      setSavingDraft(false);
    }
  };

  // Load draft from URL param ?draft=<id>
  useEffect(() => {
    const urlDraftId = searchParams.get("draft");
    if (urlDraftId) {
      verificationApi.getById(urlDraftId).then((res: any) => {
        const d = res.request || res;
        setDraftId(urlDraftId);
        setFormData({
          firstName: d.firstName || "",
          lastName: d.lastName || "",
          studentNumber: d.studentNumber || "",
          schoolId: d.schoolId ? String(d.schoolId) : "",
          campusId: d.campusId ? String(d.campusId) : "",
          programmeId: d.programmeId ? String(d.programmeId) : "",
          yearOfPassing: d.yearOfPassing || "",
          cgpa: d.cgpa || "",
          stream: d.stream || "",
          semester: d.semester || "",
          contactNumber: d.contactNumber || "",
          receiverEmail: d.receiverEmail || "",
        });
        if (d.attachments && d.attachments.length > 0) {
          setDraftAttachments(d.attachments.map((a: any) => ({
            fileCategory: a.fileCategory,
            originalName: a.originalName,
          })));
        }
        if (d.yearOfPassing) {
          setRecordType(Number(d.yearOfPassing) < 2014 ? "old" : "new");
        }
        if (d.requestType) {
          setFeeType(d.requestType === "Urgent" ? "urgent" : "regular");
        }
        setDraftRestored(true);
      }).catch(() => setDraftRestored(true));
    } else {
      // Fall back to localStorage draft for non-draft-URL visits
      const saved = localStorage.getItem("thirdPartyDraft");
      if (saved) {
        try {
          const draft = JSON.parse(saved);
          if (draft.formData) setFormData(draft.formData);
          if (draft.recordType) setRecordType(draft.recordType);
          if (draft.feeType) setFeeType(draft.feeType);
        } catch { /* ignore */ }
      }
      setDraftRestored(true);
    }
  }, []);

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  // Find selected school/campus/programme names for display
  const selectedSchool = schools.find((s) => String(s.id) === formData.schoolId);
  const selectedCampus = campuses.find((c) => String(c.id) === formData.campusId);
  const selectedProgramme = programmes.find((p) => String(p.id) === formData.programmeId);

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType="Third Party"
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-4xl mx-auto w-full px-6 py-8">
        <p className="breadcrumb">
          Dashboard &rarr; Apply for Verification
        </p>

        <h2 className="page-title">
          Education Verification Request
        </h2>

        {/* YEAR & RECORD TYPE */}
        <div className="form-section">
          <h3 className="font-semibold mb-4">Year of Passing & Record Type</h3>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="form-label">Year of Passing *</label>
              <select
                className="form-select"
                value={formData.yearOfPassing}
                onChange={(e) => handleChange("yearOfPassing", e.target.value)}
              >
                <option value="">Select Year</option>
                {years.map((y) => (
                  <option key={y} value={y}>{y}</option>
                ))}
              </select>
              {formData.yearOfPassing && (
                <p className="text-xs text-muted-foreground mt-1">
                  Auto-selected: {Number(formData.yearOfPassing) < 2014 ? "Old" : "New"} Record
                </p>
              )}
            </div>
            <div>
              <label className="form-label">Record Type</label>
              <div className="flex gap-6 mt-2">
                <label className="flex items-center gap-2">
                  <input type="radio" checked={recordType === "new"} onChange={() => setRecordType("new")} />
                  <span>New Record</span>
                </label>
                <label className="flex items-center gap-2">
                  <input type="radio" checked={recordType === "old"} onChange={() => setRecordType("old")} />
                  <span>Old Record</span>
                </label>
              </div>
            </div>
          </div>
        </div>

        {recordType && (
          <>
            {/* STUDENT DETAILS */}
            <div className="form-section">
              <h3 className="font-semibold mb-4">
                Student Information
              </h3>

              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <label className="form-label">First Name *</label>
                  <input
                    className="form-input"
                    value={formData.firstName}
                    onChange={(e) =>
                      handleChange("firstName", e.target.value)
                    }
                  />
                </div>

                <div>
                  <label className="form-label">Last Name *</label>
                  <input
                    className="form-input"
                    value={formData.lastName}
                    onChange={(e) =>
                      handleChange("lastName", e.target.value)
                    }
                  />
                </div>

                <div>
                  <label className="form-label">Student Number *</label>
                  <input
                    className="form-input"
                    value={formData.studentNumber}
                    onChange={(e) =>
                      handleChange("studentNumber", e.target.value)
                    }
                  />
                </div>

                <div>
                  <label className="form-label">School *</label>
                  <select
                    className="form-select"
                    value={formData.schoolId}
                    onChange={(e) =>
                      handleChange("schoolId", e.target.value)
                    }
                  >
                    <option value="">Select</option>
                    {schools.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.fullName}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="form-label">Campus</label>
                  <select
                    className="form-select"
                    value={formData.campusId}
                    onChange={(e) =>
                      handleChange("campusId", e.target.value)
                    }
                    disabled={!formData.schoolId || loadingMaster}
                  >
                    <option value="">Select</option>
                    {campuses.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="form-label">Programme *</label>
                  <select
                    className="form-select"
                    value={formData.programmeId}
                    onChange={(e) =>
                      handleChange("programmeId", e.target.value)
                    }
                    disabled={!formData.schoolId || loadingMaster}
                  >
                    <option value="">Select</option>
                    {programmes.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="form-label">CGPA / Percentage as per Marksheet</label>
                  <input
                    className="form-input"
                    placeholder="e.g. 8.5 or 75%"
                    value={formData.cgpa}
                    onChange={(e) =>
                      handleChange("cgpa", e.target.value)
                    }
                  />
                </div>

                <div>
                  <label className="form-label">Stream</label>
                  <input
                    className="form-input"
                    value={formData.stream}
                    onChange={(e) => handleChange("stream", e.target.value)}
                    placeholder="e.g. Science, Commerce, Arts"
                  />
                </div>

                <div>
                  <label className="form-label">Semester</label>
                  <select
                    className="form-select"
                    value={formData.semester}
                    onChange={(e) => handleChange("semester", e.target.value)}
                  >
                    <option value="">Select Semester</option>
                    {Array.from({ length: 15 }, (_, i) => i + 1).map((s) => (
                      <option key={s} value={String(s)}>Semester {s}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="form-label">Contact Number *</label>
                  <input
                    className="form-input"
                    type="tel"
                    maxLength={10}
                    placeholder="10-digit contact number"
                    value={formData.contactNumber}
                    onChange={(e) =>
                      handleChange("contactNumber", e.target.value)
                    }
                  />
                </div>

                <div>
                  <label className="form-label">Receiver Email *</label>
                  <input
                    className="form-input"
                    type="email"
                    placeholder="Email for receiving approved doc"
                    value={formData.receiverEmail}
                    onChange={(e) =>
                      handleChange("receiverEmail", e.target.value)
                    }
                  />
                </div>
              </div>
            </div>

            {/* FILE UPLOAD */}
            <div className="form-section">
              <h3 className="font-semibold mb-4">Upload Documents *</h3>
              {draftAttachments.length > 0 && (
                <div className="mb-3 p-3 bg-green-50 border border-green-200 rounded text-sm text-green-800">
                  <p className="font-medium mb-1">Documents already saved in this draft:</p>
                  <ul className="list-disc list-inside space-y-0.5">
                    {draftAttachments.map((a, i) => (
                      <li key={i}>{a.originalName} <span className="text-green-600">({a.fileCategory === "degree_certificate" ? "Degree Certificate" : "Marksheet"})</span></li>
                    ))}
                  </ul>
                  <p className="mt-1 text-xs text-green-700">You can upload new files below to replace them, or leave empty to keep existing ones.</p>
                </div>
              )}
              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <label className="form-label">Degree Certificate {draftAttachments.some(a => a.fileCategory === "degree_certificate") ? "(already uploaded — replace?)" : "*"}</label>
                  <input
                    type="file"
                    className="form-input"
                    accept=".pdf,.jpg,.jpeg,.png"
                    onChange={(e) => setDegreeCertFile(e.target.files?.[0] || null)}
                  />
                </div>
                <div>
                  <label className="form-label">Marksheet {draftAttachments.some(a => a.fileCategory === "marksheet") ? "(already uploaded — replace?)" : "*"}</label>
                  <input
                    type="file"
                    className="form-input"
                    accept=".pdf,.jpg,.jpeg,.png"
                    onChange={(e) => setMarksheetFile(e.target.files?.[0] || null)}
                  />
                </div>
              </div>
            </div>

            {/* FEE SECTION */}
            <div className="form-section">
              <h3 className="font-semibold mb-4">
                Fee & Payment
              </h3>

              {isFeeExempt ? (
                <div className="bg-green-50 border border-green-300 p-4 rounded text-sm">
                  This agency has an approved <strong>fee exemption</strong>{" \u2014 "}the verification fee is waived.
                  This request will skip the payment gateway and go directly for review.
                </div>
              ) : (
                <>
                  <div className="flex gap-6 mb-4">
                    <label className="flex items-center gap-2">
                      <input
                        type="radio"
                        checked={feeType === "regular"}
                        onChange={() => setFeeType("regular")}
                      />
                      <span>Regular</span>
                    </label>

                    <label className="flex items-center gap-2">
                      <input
                        type="radio"
                        checked={feeType === "urgent"}
                        onChange={() => setFeeType("urgent")}
                      />
                      <span>Urgent <span className="text-muted-foreground text-sm">(with extra charges)</span></span>
                    </label>
                  </div>

                  <div className="bg-muted p-4 border border-border">
                    <div className="flex justify-between text-sm">
                      <span>Base Fee</span>
                      <span>{"\u20B9"}{feeData.base_amount}</span>
                    </div>

                    <div className="flex justify-between text-sm mt-1">
                      <span>GST {feeData.gst_amount > 0 ? "(18%)" : "(not applicable \u2014 currently enrolled)"}</span>
                      <span>{"\u20B9"}{feeData.gst_amount.toFixed(2)}</span>
                    </div>

                    <div className="flex justify-between font-semibold mt-2 border-t pt-2">
                      <span>Total Payable</span>
                      <span>{"\u20B9"}{feeData.amount_payable.toFixed(2)}</span>
                    </div>
                  </div>
                </>
              )}
            </div>

            <div className="flex flex-wrap gap-3 mt-6">
              <button
                onClick={handleProceedPayment}
                className="btn-primary"
                disabled={submitting}
              >
                Proceed to Payment
              </button>

              <button
                onClick={handleSaveDraft}
                className="btn-secondary"
                disabled={submitting || savingDraft}
              >
                {savingDraft ? "Saving..." : draftId ? "Update Draft" : "Save as Draft"}
              </button>

              <button
                onClick={() => navigate("/third-party/dashboard")}
                className="btn-secondary"
              >
                Back to Home
              </button>
            </div>
          </>
        )}
      </main>

      <PortalFooter />

      {/* Payment Confirmation Modal */}
      {showPaymentModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white w-[420px] p-6 rounded shadow-lg">
            <h3 className="text-lg font-semibold mb-2">
              Confirm Payment
            </h3>

            <p className="text-sm text-muted-foreground mb-4">
              You will be redirected to the GrayQuest secure payment gateway to complete payment for Education Verification.
            </p>

            <div className="space-y-3">
              <button
                onClick={handlePaymentSuccess}
                className="btn-primary w-full"
                disabled={submitting}
              >
                {submitting ? "Processing..." : "Proceed to Payment"}
              </button>

              <button
                onClick={() => setShowPaymentModal(false)}
                className="btn-secondary w-full"
                disabled={submitting}
              >
                Cancel
              </button>
            </div>

            <p className="text-xs text-muted-foreground mt-4">
              * You will be redirected to GrayQuest's secure payment page to complete your transaction.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default ThirdPartyApplyPage;
