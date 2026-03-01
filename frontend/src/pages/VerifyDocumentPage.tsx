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
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [submittedRequest, setSubmittedRequest] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [payingLoading, setPayingLoading] = useState(false);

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
  useEffect(() => {
    if (schoolId) {
      masterApi.getCampuses(Number(schoolId)).then((res) => setCampuses(res.campuses)).catch(() => {});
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

      // Use PUBLIC endpoint - no auth required
      const result = await verificationApi.createPublic(formData);
      setSubmittedRequest(result);
      setShowPaymentModal(true);
      toast({ title: "Application Submitted", description: "Proceed with payment to complete your request." });
    } catch (err: any) {
      toast({ title: "Submission Failed", description: err.message || "Could not submit application", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  const handlePaymentComplete = async () => {
    if (!submittedRequest) return;
    setPayingLoading(true);
    try {
      await paymentApi.initiatePublic({ verificationId: submittedRequest.id, paymentMethod: "Card" });
      await paymentApi.callbackPublic({
        verificationId: submittedRequest.id,
        transactionId: `TXN-${submittedRequest.id.substring(0, 8).toUpperCase()}`,
        status: "completed",
        bankDetails: "Payment Gateway",
      });
      setShowPaymentModal(false);
      toast({ title: "Payment Successful", description: "Your verification request has been received." });
      // Store tracking info and navigate to success
      sessionStorage.setItem("trackingNumber", submittedRequest.trackingNumber);
      sessionStorage.setItem("trackingEmail", receiverEmail);
      sessionStorage.setItem("submittedRequestId", submittedRequest.id);
      navigate("/verification-success");
    } catch (err: any) {
      toast({ title: "Payment Failed", description: err.message || "Payment could not be processed", variant: "destructive" });
    } finally {
      setPayingLoading(false);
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
              <label className="block text-sm font-medium mb-1">SAP/Registration Number<span className="text-red-500">*</span></label>
              <input type="text" placeholder="Enter SAP/Registration Number" value={studentNumber} onChange={(e) => setStudentNumber(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">First Name<span className="text-red-500">*</span></label>
              <input type="text" placeholder="First Name" value={firstName} onChange={(e) => setFirstName(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Last Name<span className="text-red-500">*</span></label>
              <input type="text" placeholder="Last Name" value={lastName} onChange={(e) => setLastName(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">School Name<span className="text-red-500">*</span></label>
              <select value={schoolId} onChange={(e) => setSchoolId(e.target.value ? Number(e.target.value) : "")} className="w-full border rounded px-3 py-2">
                <option value="">Select School</option>
                {schools.map((s) => (<option key={s.id} value={s.id}>{s.fullName}</option>))}
              </select>
            </div>
          </div>

          {/* Row 2: Campus, Programme, Stream */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Campus Name<span className="text-red-500">*</span></label>
              <select value={campusId} onChange={(e) => setCampusId(e.target.value ? Number(e.target.value) : "")} className="w-full border rounded px-3 py-2">
                <option value="">Select Campus</option>
                {campuses.map((c) => (<option key={c.id} value={c.id}>{c.name}</option>))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Programme Name<span className="text-red-500">*</span></label>
              <select value={programmeId} onChange={(e) => setProgrammeId(e.target.value ? Number(e.target.value) : "")} className="w-full border rounded px-3 py-2">
                <option value="">Select Programme</option>
                {programmes.map((p) => (<option key={p.id} value={p.id}>{p.name}</option>))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Stream</label>
              <input type="text" placeholder="Stream" value={stream} onChange={(e) => setStream(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
          </div>

          {/* Row 3: Semester, Year of Passing, CGPA */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Semester</label>
              <input type="text" placeholder="Semester" value={semester} onChange={(e) => setSemester(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Year of Passing<span className="text-red-500">*</span></label>
              <select value={yearOfPassing} onChange={(e) => setYearOfPassing(e.target.value)} className="w-full border rounded px-3 py-2">
                <option value="">Select Year of Passing</option>
                {YEAR_OPTIONS.map((y) => (<option key={y} value={y}>{y}</option>))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">CGPA</label>
              <input type="text" placeholder="CGPA" value={cgpa} onChange={(e) => setCgpa(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
          </div>

          {/* Row 4: Contact, Email, Request Type */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Contact Number<span className="text-red-500">*</span></label>
              <input type="tel" placeholder="10-digit contact number" value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} maxLength={10} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Email for Receiving Approved Doc<span className="text-red-500">*</span></label>
              <input type="email" placeholder="Email" value={receiverEmail} onChange={(e) => setReceiverEmail(e.target.value)} className="w-full border rounded px-3 py-2" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">Request Type<span className="text-red-500">*</span></label>
              <div className="space-y-2">
                <label className="flex items-center cursor-pointer">
                  <input type="radio" name="requestType" value="Regular" checked={requestType === "Regular"} onChange={() => setRequestType("Regular")} className="mr-2" />
                  <span className="text-sm">Regular</span>
                </label>
                <label className="flex items-center cursor-pointer">
                  <input type="radio" name="requestType" value="Urgent" checked={requestType === "Urgent"} onChange={() => setRequestType("Urgent")} className="mr-2" />
                  <span className="text-sm">Urgent</span>
                </label>
              </div>
            </div>
          </div>

          {/* Amount Payable */}
          <div>
            <label className="block text-sm font-medium mb-1">Total Amount to Pay (including GST)</label>
            <div className="flex items-end gap-4">
              <div className="w-48 border rounded px-3 py-2 bg-gray-50">
                <span className="text-sm font-medium">{feeData.amount_payable > 0 ? `Rs. ${feeData.amount_payable}/-` : "--"}</span>
              </div>
              <span className="text-sm text-gray-600">(including 18% GST)</span>
            </div>
          </div>

          {/* Upload Degree Certificate */}
          <div>
            <label className="block text-sm font-medium mb-2">Upload Degree Certificate (PDF)<span className="text-red-500">*</span></label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Degree Certificate")) setDegreeCertificateFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-gray-600">{degreeCertificateFile ? degreeCertificateFile.name : "No file chosen"}</span>
            </div>
          </div>

          {/* Upload Marksheet */}
          <div>
            <label className="block text-sm font-medium mb-2">Upload All Year Marksheets (single PDF)<span className="text-red-500">*</span></label>
            <div className="flex items-center gap-3">
              <label className="bg-yellow-100 border border-yellow-300 rounded px-4 py-2 cursor-pointer hover:bg-yellow-50">
                Choose file
                <input type="file" accept="application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f && validatePdfFile(f, "Marksheet")) setMarksheetFile(f); else e.currentTarget.value = ""; }} className="hidden" />
              </label>
              <span className="text-sm text-gray-600">{marksheetFile ? marksheetFile.name : "No file chosen"}</span>
            </div>
          </div>

          {/* Proceed to Payment */}
          <div className="flex justify-center py-4">
            <button onClick={handleProceedToPayment} disabled={loading} className="bg-orange-500 text-white px-12 py-2 rounded font-medium hover:bg-orange-600 disabled:opacity-50">
              {loading ? "Submitting..." : "Proceed to Payment"}
            </button>
          </div>

          <div className="mt-8 p-4 bg-gray-50 border rounded">
            <p className="text-sm text-gray-700">
              In case of applications received from Bar Councils/ Pharma Councils, Government employers like Railways, PWD etc will skip the payment gateway.
            </p>
          </div>
        </div>
      </main>

      {/* Payment Modal */}
      {showPaymentModal && submittedRequest && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-lg max-w-md w-full p-8">
            <div className="text-center mb-6">
              <div className="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-4"><span className="text-2xl">&#128179;</span></div>
              <h2 className="text-2xl font-bold">Payment Required</h2>
            </div>
            <div className="bg-gray-50 p-4 rounded mb-6 space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-gray-600">Base Amount:</span>
                <span className="font-medium">Rs. {submittedRequest.baseAmount}/-</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-gray-600">GST (18%):</span>
                <span className="font-medium">Rs. {submittedRequest.gstAmount}/-</span>
              </div>
              <div className="border-t pt-2 flex justify-between">
                <span className="font-semibold">Total Payable:</span>
                <span className="font-bold text-lg text-blue-600">Rs. {submittedRequest.amountPayable}/-</span>
              </div>
            </div>
            <div className="mb-6">
              <p className="text-sm text-gray-700 mb-3">Select Payment Method:</p>
              <div className="space-y-2">
                {["Card", "UPI/QR Code", "Netbanking", "Wallet", "Pay Later"].map((method) => (
                  <label key={method} className="flex items-center p-2 border rounded cursor-pointer hover:bg-gray-50">
                    <input type="radio" name="payment" defaultChecked={method === "Card"} className="mr-3" />
                    <span className="text-sm font-medium">{method}</span>
                  </label>
                ))}
              </div>
            </div>
            <div className="flex gap-3">
              <button onClick={() => setShowPaymentModal(false)} className="flex-1 px-4 py-2 border rounded font-medium hover:bg-gray-50">Cancel</button>
              <button onClick={handlePaymentComplete} disabled={payingLoading} className="flex-1 px-4 py-2 bg-blue-500 text-white rounded font-medium hover:bg-blue-600 disabled:opacity-50">
                {payingLoading ? "Processing..." : "Pay Now"}
              </button>
            </div>
          </div>
        </div>
      )}

      <PortalFooter />
    </div>
  );
};

export default VerifyDocumentPage;
