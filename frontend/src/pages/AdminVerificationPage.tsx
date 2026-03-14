import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { adminApi } from "@/api/admin";
import { verificationApi } from "@/api/verificationRequests";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const AdminVerificationPage = () => {
  const navigate = useNavigate();
  const { id } = useParams();
  const { logout } = useAuth();

  const [request, setRequest] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [action, setAction] = useState<"approved" | "not-approved" | "forward" | null>(null);
  const [selectedAdminId, setSelectedAdminId] = useState<string>("");
  const [rejectionReason, setRejectionReason] = useState<string>("");
  const [approvalFile, setApprovalFile] = useState<File | null>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [admins, setAdmins] = useState<any[]>([]);

  useEffect(() => {
    if (!id) return;
    fetchRequest();
    fetchAdmins();
  }, [id]);

  const fetchRequest = async () => {
    setLoading(true);
    try {
      const res = await adminApi.getVerificationRequest(id!);
      setRequest(res.request || res);
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message || "Failed to load request details",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const fetchAdmins = async () => {
    try {
      const res = await adminApi.getAdmins();
      setAdmins(res.admins || res || []);
    } catch (err: any) {
      // Silently fail - forward option just won't have admins
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const handleUploadDocument = async () => {
    if (!uploadFile || !id) return;
    try {
      const formData = new FormData();
      formData.append("document", uploadFile);
      await adminApi.uploadDocument(id, formData);
      toast({
        title: "Document Uploaded",
        description: "Document has been uploaded successfully.",
      });
      setUploadFile(null);
      fetchRequest();
    } catch (err: any) {
      toast({
        title: "Upload Failed",
        description: err.message || "Failed to upload document",
        variant: "destructive",
      });
    }
  };

  const handleSubmit = async () => {
    if (!request || !id) return;

    if (!action) {
      toast({
        title: "Missing Action",
        description: "Please select an action.",
        variant: "destructive",
      });
      return;
    }

    setSubmitting(true);

    try {
      if (action === "approved") {
        if (!approvalFile) {
          toast({
            title: "Missing Document",
            description: "Please upload a verification document before approving.",
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        const formData = new FormData();
        formData.append("document", approvalFile);
        await adminApi.approveVerification(id, formData);

        toast({
          title: "Verification Approved",
          description: `Verification document uploaded! Email sent to ${request.receiverEmail || "the applicant"}.`,
        });

        navigate("/admin/dashboard");
      } else if (action === "not-approved") {
        if (!rejectionReason.trim()) {
          toast({
            title: "Missing Rejection Reason",
            description: "Please provide a reason for rejection.",
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        await adminApi.rejectVerification(id, rejectionReason);

        toast({
          title: "Verification Rejected",
          description: `Rejection document generated! Email sent to ${request.receiverEmail || "the applicant"}.`,
        });

        navigate("/admin/dashboard");
      } else if (action === "forward") {
        if (!selectedAdminId) {
          toast({
            title: "Missing Reviewer",
            description: "Please select an admin to forward the request to.",
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        await adminApi.forwardForReview(id, { admin_ids: [selectedAdminId] });

        const selectedAdmin = admins.find(
          (a: any) => String(a.id || a._id) === selectedAdminId
        );
        const adminLabel = selectedAdmin
          ? selectedAdmin.full_name || selectedAdmin.username || selectedAdmin.email
          : selectedAdminId;

        toast({
          title: "Forwarded for Review",
          description: `Request forwarded to ${adminLabel}.`,
        });

        navigate("/admin/dashboard");
      }
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message || "An error occurred while processing the request",
        variant: "destructive",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const formatDate = (dateStr: string | undefined) => {
    if (!dateStr) return "N/A";
    try {
      return new Date(dateStr).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return dateStr;
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">Loading request...</p>
      </div>
    );
  }

  if (!request) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">Request not found.</p>
      </div>
    );
  }

  // Build attachment links
  const attachments = request.attachments || [];
  const payment = request.payment || {};

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType="Examination Department"
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-4xl mx-auto w-full px-6 py-8">
        <h1 className="text-xl font-bold mb-8">Document Approval</h1>

        {/* Document Request Details Table */}
        <div className="table-wrapper mb-8">
          <table className="portal-table">
            <tbody>
              <tr>
                <td className="font-medium bg-muted/50 w-1/3">
                  Document request details:
                </td>
                <td>Education Verification Confirmation</td>
              </tr>
              <tr>
                <td className="font-medium">Request Type:</td>
                <td>{request.requestType || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">School Name:</td>
                <td>{request.schoolName || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Campus Name:</td>
                <td>{request.campusName || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Programme Name:</td>
                <td>{request.programmeName || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Year of Passing:</td>
                <td>{request.yearOfPassing || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">CGPA:</td>
                <td>{request.cgpa || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Student SAP/Registration Number:</td>
                <td>{request.studentNumber || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Institute:</td>
                <td>{request.institute || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">First Name:</td>
                <td>{request.firstName || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Last Name:</td>
                <td>{request.lastName || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Contact Number:</td>
                <td>{request.contactNumber || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Receiver Email:</td>
                <td>{request.receiverEmail || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Requested By:</td>
                <td>{request.requesterType || "N/A"}</td>
              </tr>
              {request.requesterType === "agency" && (
                <tr>
                  <td className="font-medium">Agency Name:</td>
                  <td>{request.agencyName || "N/A"}</td>
                </tr>
              )}
              <tr>
                <td className="font-medium">Amount Payable:</td>
                <td>{request.amountPayable != null ? `Rs. ${request.amountPayable}` : "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Status:</td>
                <td>{request.status || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Created Date:</td>
                <td>{formatDate(request.createdAt || request.created_at)}</td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* Payment Information */}
        <div className="table-wrapper mb-8">
          <h3 className="font-medium mb-3">Payment Information</h3>
          <table className="portal-table">
            <tbody>
              <tr>
                <td className="font-medium bg-muted/50 w-1/3">Payment Status:</td>
                <td>{payment.status || request.paymentStatus || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Amount Paid:</td>
                <td>{payment.amount != null ? `Rs. ${payment.amount}` : (request.amountPayable != null ? `Rs. ${request.amountPayable}` : "N/A")}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Application Code:</td>
                <td>{payment.gqApplicationCode || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Order Code:</td>
                <td>{payment.gqOrderCode || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Reference ID:</td>
                <td>{payment.gqReferenceId || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Bank Reference ID:</td>
                <td>{payment.gqBankReferenceId || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Payment Method:</td>
                <td>{payment.gqPaymentMethod || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">GQ Payment Code:</td>
                <td>{payment.gqPaymentCode || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Invoice Number:</td>
                <td>{payment.invoiceNumber || "N/A"}</td>
              </tr>
              <tr>
                <td className="font-medium">Transaction ID:</td>
                <td>{payment.transactionId || payment.mihpayid || "N/A"}</td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* View Attachments */}
        {attachments.length > 0 && (
          <div className="mb-6">
            <h3 className="font-medium mb-2">Submitted Documents:</h3>
            {attachments.map((att: any) => {
              const url = verificationApi.getAttachmentUrl(id!, att.id || att.attachmentId);
              return (
                <a
                  key={att.id || att.attachmentId}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary underline mb-2 block hover:opacity-80"
                >
                  View {att.originalName || att.fileCategory || "Document"}
                </a>
              );
            })}
          </div>
        )}

        {/* Fallback: if API returns flat file fields instead of attachments array */}
        {attachments.length === 0 && request.degreeCertificateId && (
          <a
            href={verificationApi.getAttachmentUrl(id!, request.degreeCertificateId)}
            target="_blank"
            rel="noreferrer"
            className="text-primary underline mb-2 block hover:opacity-80"
          >
            View Degree Certificate
          </a>
        )}
        {attachments.length === 0 && request.marksheetId && (
          <a
            href={verificationApi.getAttachmentUrl(id!, request.marksheetId)}
            target="_blank"
            rel="noreferrer"
            className="text-primary underline mb-6 block hover:opacity-80"
          >
            View Marksheet
          </a>
        )}

        {/* Upload Document */}
        <div className="form-section">
          <h3 className="font-medium mb-3">Upload Additional Document:</h3>
          <div className="flex gap-3 items-end">
            <div className="flex-1">
              <input
                type="file"
                className="form-input"
                accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              />
            </div>
            <button
              onClick={handleUploadDocument}
              disabled={!uploadFile}
              className="btn-primary btn-sm"
            >
              Upload
            </button>
          </div>
        </div>

        {/* Approval Options */}
        <div className="form-section">
          <div className="space-y-3">
            <div className="flex items-center">
              <input
                type="radio"
                id="approved"
                name="approval"
                value="approved"
                checked={action === "approved"}
                onChange={() => setAction("approved")}
                className="mr-3"
              />
              <label htmlFor="approved" className="cursor-pointer font-medium">
                Approved - Upload Verification Document
              </label>
            </div>
            <div className="flex items-center">
              <input
                type="radio"
                id="not_approved"
                name="approval"
                value="not_approved"
                checked={action === "not-approved"}
                onChange={() => setAction("not-approved")}
                className="mr-3"
              />
              <label htmlFor="not_approved" className="cursor-pointer font-medium">
                Not Approved - Generate Rejection Document
              </label>
            </div>
            <div className="flex items-center">
              <input
                type="radio"
                id="forward"
                name="approval"
                value="forward"
                checked={action === "forward"}
                onChange={() => setAction("forward")}
                className="mr-3"
              />
              <label htmlFor="forward" className="cursor-pointer font-medium">
                Forward for review
              </label>
            </div>
          </div>
        </div>

        {/* Approval File Upload Section */}
        {action === "approved" && (
          <div className="form-section border-l-4 border-l-green-600">
            <label className="form-label">Upload Verification Document:</label>
            <input
              type="file"
              className="form-input"
              accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
              onChange={(e) => setApprovalFile(e.target.files?.[0] || null)}
            />
            {approvalFile && (
              <p className="text-xs text-muted-foreground mt-2">
                Selected: {approvalFile.name}
              </p>
            )}
            <p className="text-xs text-muted-foreground mt-2">
              Upload the verification document. It will be shared with the applicant via email.
            </p>
          </div>
        )}

        {/* Rejection Reason Section */}
        {action === "not-approved" && (
          <div className="form-section border-l-4 border-l-destructive">
            <label className="form-label">Reason for Rejection:</label>
            <textarea
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              placeholder="Enter reason for rejection (will appear on rejection document)..."
              className="form-textarea"
              rows={4}
            />
            <p className="text-xs text-muted-foreground mt-2">
              This reason will be included in the rejection document sent to the student.
            </p>
          </div>
        )}

        {/* Forward Admin Selection Section */}
        {action === "forward" && (
          <div className="form-section border-l-4 border-l-primary">
            <label className="form-label">Select Admin to Forward To:</label>
            <select
              value={selectedAdminId}
              onChange={(e) => setSelectedAdminId(e.target.value)}
              className="form-input"
            >
              <option value="">-- Select an admin --</option>
              {admins.map((admin: any) => (
                <option key={admin.id || admin._id} value={String(admin.id || admin._id)}>
                  {admin.full_name || admin.username} {admin.email ? `(${admin.email})` : ""}
                </option>
              ))}
            </select>
            <p className="text-xs text-muted-foreground mt-2">
              Select an admin user to forward this request for review.
            </p>
          </div>
        )}

        {/* Submit Button */}
        <div className="flex justify-center pb-8">
          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="btn-primary px-12"
          >
            {submitting ? "Processing..." : "Submit"}
          </button>
        </div>

        {/* Note at bottom */}
        <p className="text-center text-sm text-muted-foreground mt-6">
          Admin uploads verification document manually, which is shared with the applicant via email
        </p>
        <p className="text-center text-sm text-muted-foreground mt-2">
          Student will receive approval/rejection document on their registered email ID
        </p>
      </main>

      <PortalFooter />
    </div>
  );
};

export default AdminVerificationPage;
