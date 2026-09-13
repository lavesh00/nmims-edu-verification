import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { masterApi } from "@/api/master";
import { verificationApi } from "@/api/verificationRequests";
import { paymentApi } from "@/api/payments";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const YEAR_OPTIONS = ["Pursuing", ...Array.from({ length: 30 }, (_, i) => String(new Date().getFullYear() - i))];
const MAX_UPLOAD_SIZE_MB = 5;
const MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024;

const VerifyDocumentPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  // Master data from API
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
  const [receiverEmail, setReceiverEmail] = useState("");
  const [requestType, setRequestType] = useState<"Regular" | "Urgent">("Regular");
  const [degreeCertificateFile, setDegreeCertificateFile] = useState<File | null>(null);
  const [marksheetFile, setMarksheetFile] = useState<File | null>(null);

  // Fee calculation
  const [feeData, setFeeData] = useState({ base_amount: 0, gst_amount: 0, amount_payable: 0 });

  // Load schools on mount
  useEffect(() => {
    masterApi.getSchools().then((res) => setSchools(res.schools)).catch(() => {});
  }, []);

  // Load campuses when school changes
  // "Unknown / Campus Not Known" is only meant for agency/third-party
  // submissions, where the requester may not know the candidate's campus —
  // a student applying for themselves always knows their own campus.
  useEffect(() => {
    if (schoolId) {
      masterApi.getCampuses(Number(schoolId))
        .then((res) => setCampuses(res.campuses.filter((c) => c.name !== "Unknown / Campus Not Known")))
        .catch(() => {});
      setCampusId("");
      setProgrammeId("");
      setProgrammes([]);
    }
  }, [schoolId]);

  // Load programmes when campus changes
  useEffect(() => {
    if (schoolId && campusId) {
      masterApi.getProgrammes(Number(schoolId), Number(campusId)).then((res) => setProgrammes(res.programmes)).catch(() => {});
      setProgrammeId("");
    }
  }, [schoolId, campusId]);

  // Calculate fee when year/type changes
  useEffect(() => {
    if (yearOfPassing && requestType) {
      masterApi.calculateFee(yearOfPassing, requestType).then(setFeeData).catch(() => {});
    } else {
      setFeeData({ base_amount: 0, gst_amount: 0, amount_payable: 0 });
    }
  }, [yearOfPassing, requestType]);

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

  const handleProceedToPayment = async () => {
    if (!studentNumber || !firstName || !lastName || !schoolId || !campusId || !programmeId || !yearOfPassing || !contactNumber || !receiverEmail) {
      toast({ title: "Missing Information", description: "Please fill all required fields.", variant: "destructive" });
      return;
    }
    if (!degreeCertificateFile || !marksheetFile) {
      toast({ title: "Missing Files", description: "Please upload both Degree Certificate and Marksheet.", variant: "destructive" });
      return;
    }
    if (!validatePdfFile(degreeCertificateFile, "Degree Certificate") || !validatePdfFile(marksheetFile, "Marksheet")) return;
    if (contactNumber.replace(/\D/g, "").length !== 10) {
      toast({ title: "Invalid Contact Number", description: "Please enter a valid 10-digit contact number.", variant: "destructive" });
      return;
    }

    setLoading(true);
    try {
      // Step 1: Submit the verification request
      const formData = new FormData();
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
      formData.append("receiver_email", receiverEmail);
      formData.append("request_type", requestType);
      formData.append("requester_type", "student");
      formData.append("degree_certificate", degreeCertificateFile);
      formData.append("marksheet", marksheetFile);

      const result = await verificationApi.createPublic(formData);

      toast({ title: "Application Submitted", description: "Redirecting to payment gateway..." });

      // Step 2: Create GrayQuest payment order and redirect
      const paymentResult = await paymentApi.initiatePublic({
        verificationId: result.id,
      });

      // Store info for when user returns from payment
      sessionStorage.setItem("trackingNumber", result.trackingNumber);
      sessionStorage.setItem("trackingEmail", receiverEmail);
      sessionStorage.setItem("submittedRequestId", result.id);

      // Redirect to GrayQuest payment page
      window.location.href = paymentResult.redirect_url;
    } catch (err: any) {
      toast({ title: "Submission Failed", description: err.message || "Could not process your request", variant: "destructive" });
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-8">
        <div className="space-y-6">
          {/* Row 1: Student Number, First Name, Last Name, School */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="form-label">SAP/Registration Number<span className="text-red-500">*</span></label>
              <input type="text" placeholder="Enter SAP/Registration Number" value={studentNumber} onChange={(e) => setStudentNumber(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">First Name<span className="text-red-500">*</span></label>
              <input type="text" placeholder="First Name" value={firstName} onChange={(e) => setFirstName(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">Last Name<span className="text-red-500">*</span></label>
              <input type="text" placeholder="Last Name" value={lastName} onChange={(e) => setLastName(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">School Name<span className="text-red-500">*</span></label>
              <select value={schoolId} onChange={(e) => setSchoolId(e.target.value ? Number(e.target.value) : "")} className="form-input">
                <option value="">Select School</option>
                {schools.map((s) => (<option key={s.id} value={s.id}>{s.fullName}</option>))}
              </select>
            </div>
          </div>

          {/* Row 2: Campus, Programme, Stream */}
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
              <input type="text" placeholder="Stream" value={stream} onChange={(e) => setStream(e.target.value)} className="form-input" />
            </div>
          </div>

          {/* Row 3: Semester, Year of Passing, CGPA */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="form-label">Semester</label>
              <select value={semester} onChange={(e) => setSemester(e.target.value)} className="form-input">
                <option value="">Select Semester</option>
                {Array.from({ length: 15 }, (_, i) => i + 1).map((s) => (
                  <option key={s} value={String(s)}>Semester {s}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label">Year of Passing<span className="text-red-500">*</span></label>
              <select value={yearOfPassing} onChange={(e) => setYearOfPassing(e.target.value)} className="form-input">
                <option value="">Select Year of Passing</option>
                {YEAR_OPTIONS.map((y) => (<option key={y} value={y}>{y}</option>))}
              </select>
            </div>
            <div>
              <label className="form-label">CGPA / Percentage as per Marksheet</label>
              <input type="text" placeholder="e.g. 8.5 or 75%" value={cgpa} onChange={(e) => setCgpa(e.target.value)} className="form-input" />
            </div>
          </div>

          {/* Row 4: Contact, Email, Request Type */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="form-label">Contact Number<span className="text-red-500">*</span></label>
              <input type="tel" placeholder="10-digit contact number" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} maxLength={10} className="form-input" />
            </div>
            <div>
              <label className="form-label">Email for Receiving Approved Doc<span className="text-red-500">*</span></label>
              <input type="email" placeholder="Email" value={receiverEmail} onChange={(e) => setReceiverEmail(e.target.value)} className="form-input" />
            </div>
            <div>
              <label className="form-label">Request Type<span className="text-red-500">*</span></label>
              <div className="space-y-2">
                <label className="flex items-center cursor-pointer">
                  <input type="radio" name="requestType" value="Regular" checked={requestType === "Regular"} onChange={() => setRequestType("Regular")} className="mr-2" />
                  <span className="text-sm">Regular</span>
                </label>
                <label className="flex items-center cursor-pointer">
                  <input type="radio" name="requestType" value="Urgent" checked={requestType === "Urgent"} onChange={() => setRequestType("Urgent")} className="mr-2" />
                  <span className="text-sm">Urgent <span className="text-muted-foreground">(with extra charges)</span></span>
                </label>
              </div>
            </div>
          </div>

          {/* Amount Payable */}
          <div>
            <label className="form-label">Total Amount to Pay</label>
            <div className="flex items-end gap-4">
              <div className="w-48 form-input bg-muted">
                <span className="text-sm font-medium">{feeData.amount_payable > 0 ? `Rs. ${feeData.amount_payable}/-` : "--"}</span>
              </div>
              <span className="text-sm text-muted-foreground">
                {feeData.gst_amount > 0
                  ? "(including 18% GST)"
                  : yearOfPassing === "Pursuing"
                    ? "(GST not applicable for currently enrolled students)"
                    : ""}
              </span>
            </div>
          </div>

          {/* Upload Degree Certificate */}
          <div>
            <label className="form-label">Upload Degree Certificate (PDF)<span className="text-red-500">*</span></label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Degree Certificate")) setDegreeCertificateFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-muted-foreground">{degreeCertificateFile ? degreeCertificateFile.name : "No file chosen"}</span>
            </div>
          </div>

          {/* Upload Marksheet */}
          <div>
            <label className="form-label">Upload All Year Marksheets (single PDF)<span className="text-red-500">*</span></label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Marksheet")) setMarksheetFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-muted-foreground">{marksheetFile ? marksheetFile.name : "No file chosen"}</span>
            </div>
          </div>

          {/* Proceed to Payment */}
          <div className="flex justify-center py-4">
            <button onClick={handleProceedToPayment} disabled={loading} className="btn-primary px-12">
              {loading ? "Submitting..." : "Proceed to Payment"}
            </button>
          </div>

          <div className="note-box mt-8">
            <p className="text-sm">
              In case of applications received from Bar Councils/ Pharma Councils, Government employers like Railways, PWD etc will skip the payment gateway.
            </p>
          </div>
        </div>
      </main>

      <PortalFooter />
    </div>
  );
};

export default VerifyDocumentPage;
