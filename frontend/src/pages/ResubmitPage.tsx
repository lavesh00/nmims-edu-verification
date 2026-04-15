import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { masterApi } from "@/api/master";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const YEAR_OPTIONS = ["Pursuing", ...Array.from({ length: 30 }, (_, i) => String(new Date().getFullYear() - i))];
const MAX_UPLOAD_SIZE_MB = 5;
const MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024;

const ResubmitPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const trackingNumber = searchParams.get("tracking") || "";
  const email = searchParams.get("email") || "";

  const [request, setRequest] = useState<any>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  // Master data
  const [schools, setSchools] = useState<any[]>([]);
  const [campuses, setCampuses] = useState<any[]>([]);
  const [programmes, setProgrammes] = useState<any[]>([]);

  // Form fields
  const [studentNumber, setStudentNumber] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [schoolId, setSchoolId] = useState<number | "">("");
  const [campusId, setCampusId] = useState<number | "">("");
  const [programmeId, setProgrammeId] = useState<number | "">("");
  const [stream, setStream] = useState("");
  const [semester, setSemester] = useState("");
  const [yearOfPassing, setYearOfPassing] = useState("");
  const [cgpa, setCgpa] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [resubmissionReason, setResubmissionReason] = useState("");
  const [degreeCertificateFile, setDegreeCertificateFile] = useState<File | null>(null);
  const [marksheetFile, setMarksheetFile] = useState<File | null>(null);

  // Track if master data has been loaded so we can safely set IDs from the request
  const [schoolsLoaded, setSchoolsLoaded] = useState(false);
  const [campusesLoaded, setCampusesLoaded] = useState(false);
  const [programmesLoaded, setProgrammesLoaded] = useState(false);

  // Load schools on mount
  useEffect(() => {
    masterApi.getSchools().then((res) => {
      setSchools(res.schools);
      setSchoolsLoaded(true);
    }).catch(() => {});
  }, []);

  // Fetch existing application
  useEffect(() => {
    if (!trackingNumber || !email) {
      setPageLoading(false);
      return;
    }
    verificationApi
      .track(trackingNumber, email)
      .then((result) => {
        if (result.status !== "REJECTED") {
          toast({ title: "Not Eligible", description: "Only rejected applications can be resubmitted.", variant: "destructive" });
          setPageLoading(false);
          return;
        }
        setRequest(result);
        // Pre-fill form
        setStudentNumber(result.studentNumber || "");
        setFirstName(result.firstName || "");
        setLastName(result.lastName || "");
        setStream(result.stream || "");
        setSemester(result.semester || "");
        setYearOfPassing(result.yearOfPassing || "");
        setCgpa(result.cgpa || "");
        setContactNumber(result.contactNumber || "");
        // School/campus/programme IDs will be set after master data loads
      })
      .catch((err) => {
        toast({ title: "Not Found", description: err.message || "No application found.", variant: "destructive" });
      })
      .finally(() => setPageLoading(false));
  }, [trackingNumber, email]);

  // Set schoolId after schools load + request is available
  useEffect(() => {
    if (schoolsLoaded && request?.schoolId) {
      setSchoolId(request.schoolId);
    }
  }, [schoolsLoaded, request]);

  // Load campuses when school changes
  useEffect(() => {
    if (schoolId) {
      masterApi.getCampuses(Number(schoolId)).then((res) => {
        setCampuses(res.campuses);
        setCampusesLoaded(true);
      }).catch(() => {});
    } else {
      setCampuses([]);
      setCampusesLoaded(false);
    }
  }, [schoolId]);

  // Set campusId after campuses load + request is available
  useEffect(() => {
    if (campusesLoaded && request?.campusId) {
      setCampusId(request.campusId);
    }
  }, [campusesLoaded, request]);

  // Load programmes when campus changes
  useEffect(() => {
    if (schoolId && campusId) {
      masterApi.getProgrammes(Number(schoolId), Number(campusId)).then((res) => {
        setProgrammes(res.programmes);
        setProgrammesLoaded(true);
      }).catch(() => {});
    } else {
      setProgrammes([]);
      setProgrammesLoaded(false);
    }
  }, [schoolId, campusId]);

  // Set programmeId after programmes load + request is available
  useEffect(() => {
    if (programmesLoaded && request?.programmeId) {
      setProgrammeId(request.programmeId);
    }
  }, [programmesLoaded, request]);

  const validatePdfFile = (file: File, label: string) => {
    if (file.type !== "application/pdf") {
      toast({ title: "Invalid File Type", description: `${label} must be a PDF file.`, variant: "destructive" });
      return false;
    }
    if (file.size > MAX_UPLOAD_SIZE_BYTES) {
      toast({ title: "File Too Large", description: `${label} must be smaller than ${MAX_UPLOAD_SIZE_MB} MB.`, variant: "destructive" });
      return false;
    }
    return true;
  };

  const handleResubmit = async () => {
    if (!firstName || !lastName || !studentNumber || !schoolId || !campusId || !programmeId || !yearOfPassing || !contactNumber) {
      toast({ title: "Missing Information", description: "Please fill all required fields.", variant: "destructive" });
      return;
    }
    if (contactNumber.replace(/\D/g, "").length !== 10) {
      toast({ title: "Invalid Contact Number", description: "Please enter a valid 10-digit contact number.", variant: "destructive" });
      return;
    }

    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("tracking_number", trackingNumber);
      formData.append("email", email);
      formData.append("first_name", firstName);
      formData.append("last_name", lastName);
      formData.append("student_number", studentNumber);
      formData.append("school_id", String(schoolId));
      formData.append("campus_id", String(campusId));
      formData.append("programme_id", String(programmeId));
      formData.append("stream", stream);
      formData.append("semester", semester);
      formData.append("year_of_passing", yearOfPassing);
      formData.append("cgpa", cgpa);
      formData.append("contact_number", contactNumber);
      if (resubmissionReason.trim()) {
        formData.append("resubmission_reason", resubmissionReason.trim());
      }
      if (degreeCertificateFile) {
        if (!validatePdfFile(degreeCertificateFile, "Degree Certificate")) { setSubmitting(false); return; }
        formData.append("degree_certificate", degreeCertificateFile);
      }
      if (marksheetFile) {
        if (!validatePdfFile(marksheetFile, "Marksheet")) { setSubmitting(false); return; }
        formData.append("marksheet", marksheetFile);
      }

      await verificationApi.resubmit(formData);

      toast({ title: "Resubmitted Successfully", description: "Your application has been resubmitted for review." });
      // Navigate to track status
      navigate(`/track-status?tracking=${encodeURIComponent(trackingNumber)}&email=${encodeURIComponent(email)}`);
    } catch (err: any) {
      toast({ title: "Resubmission Failed", description: err.message || "Could not resubmit application.", variant: "destructive" });
    } finally {
      setSubmitting(false);
    }
  };

  if (pageLoading) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader />
        <main className="flex-1 flex items-center justify-center"><p>Loading application...</p></main>
        <PortalFooter />
      </div>
    );
  }

  if (!request) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader />
        <main className="flex-1 flex items-center justify-center flex-col gap-4">
          <p className="text-muted-foreground">No rejected application found. Please use the resubmit link from your email.</p>
          <button onClick={() => navigate("/")} className="btn-primary">Go to Home</button>
        </main>
        <PortalFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-8">
        <h1 className="text-2xl font-bold mb-2">Update & Resubmit Application</h1>
        <p className="text-sm text-muted-foreground mb-6">
          Your application was not approved. You can update the details below and resubmit — no additional payment is required.
        </p>

        {/* Rejection reason */}
        {request.rejectionReason && (
          <div className="note-box mb-6 border-l-4 border-destructive">
            <p className="text-sm font-semibold text-destructive mb-1">Reason for Rejection:</p>
            <p className="text-sm">{request.rejectionReason}</p>
          </div>
        )}

        {/* Resubmission reason */}
        <div className="mb-6">
          <label className="form-label">Reason for Resubmission<span className="text-red-500">*</span></label>
          <textarea
            value={resubmissionReason}
            onChange={(e) => setResubmissionReason(e.target.value)}
            placeholder="Briefly explain what was corrected or updated in this resubmission..."
            className="form-textarea"
            rows={3}
          />
          <p className="text-xs text-muted-foreground mt-1">This helps the admin understand what changes were made.</p>
        </div>

        <div className="space-y-6">
          {/* Row 1 */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="form-label">SAP/Registration Number<span className="text-red-500">*</span></label>
              <input type="text" value={studentNumber} onChange={(e) => setStudentNumber(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">First Name<span className="text-red-500">*</span></label>
              <input type="text" value={firstName} onChange={(e) => setFirstName(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">Last Name<span className="text-red-500">*</span></label>
              <input type="text" value={lastName} onChange={(e) => setLastName(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">School Name<span className="text-red-500">*</span></label>
              <select value={schoolId} onChange={(e) => setSchoolId(e.target.value ? Number(e.target.value) : "")} className="form-input">
                <option value="">Select School</option>
                {schools.map((s) => (<option key={s.id} value={s.id}>{s.fullName}</option>))}
              </select>
            </div>
          </div>

          {/* Row 2 */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="form-label">Campus Name<span className="text-red-500">*</span></label>
              <select value={campusId} onChange={(e) => setCampusId(e.target.value ? Number(e.target.value) : "")} className="form-input">
                <option value="">Select Campus</option>
                {campuses.map((c) => (<option key={c.id} value={c.id}>{c.name}</option>))}
              </select>
            </div>
            <div>
              <label className="form-label">Programme Name<span className="text-red-500">*</span></label>
              <select value={programmeId} onChange={(e) => setProgrammeId(e.target.value ? Number(e.target.value) : "")} className="form-input">
                <option value="">Select Programme</option>
                {programmes.map((p) => (<option key={p.id} value={p.id}>{p.name}</option>))}
              </select>
            </div>
            <div>
              <label className="form-label">Stream</label>
              <input type="text" value={stream} onChange={(e) => setStream(e.target.value)} className="form-input" />
            </div>
          </div>

          {/* Row 3 */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="form-label">Semester</label>
              <input type="text" value={semester} onChange={(e) => setSemester(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">Year of Passing<span className="text-red-500">*</span></label>
              <select value={yearOfPassing} onChange={(e) => setYearOfPassing(e.target.value)} className="form-input">
                <option value="">Select Year of Passing</option>
                {YEAR_OPTIONS.map((y) => (<option key={y} value={y}>{y}</option>))}
              </select>
            </div>
            <div>
              <label className="form-label">CGPA</label>
              <input type="text" value={cgpa} onChange={(e) => setCgpa(e.target.value)} className="form-input" />
            </div>
          </div>

          {/* Row 4 */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="form-label">Contact Number<span className="text-red-500">*</span></label>
              <input type="tel" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} maxLength={10} className="form-input" />
            </div>
            <div>
              <label className="form-label">Email (cannot be changed)</label>
              <input type="email" value={email} disabled className="form-input bg-muted" />
            </div>
          </div>

          {/* File uploads — optional on resubmit */}
          <div className="note-box">
            <p className="text-sm">File uploads are optional. Only upload new files if you want to replace the previously submitted documents.</p>
          </div>

          <div>
            <label className="form-label">Upload Degree Certificate (PDF)</label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Degree Certificate")) setDegreeCertificateFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-muted-foreground">{degreeCertificateFile ? degreeCertificateFile.name : "No file chosen (keep existing)"}</span>
            </div>
          </div>

          <div>
            <label className="form-label">Upload All Year Marksheets (single PDF)</label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Marksheet")) setMarksheetFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-muted-foreground">{marksheetFile ? marksheetFile.name : "No file chosen (keep existing)"}</span>
            </div>
          </div>

          {/* Submit */}
          <div className="flex justify-center py-4">
            <button onClick={handleResubmit} disabled={submitting} className="btn-primary px-12">
              {submitting ? "Resubmitting..." : "Resubmit Application"}
            </button>
          </div>
        </div>
      </main>
      <PortalFooter />
    </div>
  );
};

export default ResubmitPage;
