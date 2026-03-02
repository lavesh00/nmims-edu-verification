import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import BackButton from "@/components/BackButton";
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
  const [forwardEmails, setForwardEmails] = useState<string>("");
  const [rejectionReason, setRejectionReason] = useState<string>("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  useEffect(() => {
    if (!id) return;
    fetchRequest();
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
        await adminApi.approveVerification(id);

        toast({
          title: "Verification Approved",
          description: `Confirmation document generated! Email sent to ${request.receiverEmail || "the applicant"}.`,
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
        if (!forwardEmails.trim()) {
          toast({
            title: "Missing Reviewer Emails",
            description: "Please enter at least one email address to forward the request.",
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        const emailList = forwardEmails
          .split(";")
          .map((email) => email.trim())
          .filter((email) => email.length > 0);

        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        const invalidEmails = emailList.filter((email) => !emailRegex.test(email));

        if (invalidEmails.length > 0) {
          toast({
            title: "Invalid Email Format",
            description: `Invalid emails: ${invalidEmails.join(", ")}`,
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        await adminApi.forwardForReview(id, emailList);

        toast({
          title: "Forwarded for Review",
          description: `Request forwarded to ${emailList.length} reviewer(s): ${emailList.join(", ")}`,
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

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader showLogout userType="Examination Department" onLogout={handleLogout} />
        <main className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <div className="animate-pulse mb-4">
              <div className="h-8 w-48 bg-muted rounded-sm mx-auto mb-2"></div>
              <div className="h-4 w-32 bg-muted rounded-sm mx-auto"></div>
            </div>
            <p className="text-muted-foreground">Loading request...</p>
          </div>
        </main>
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

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType="Examination Department"
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-4xl mx-auto w-full px-6 py-8">
        <div className="flex items-center gap-4 mb-8">
          <BackButton label="Back to Dashboard" />
          <h1 className="text-xl font-bold">Document Approval</h1>
        </div>

        {/* Document Request Details Table */}
        <div className="card-section mb-8 overflow-hidden">
          <table className="portal-table">
            <tbody>
              <tr className="border-b">
                <td className="border-r p-4 font-semibold text-foreground bg-muted w-1/3">
                  Document request details:
                </td>
                <td className="p-4">Education Verification Confirmation</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-semibold">Name:</td>
                <td className="p-4">{request.firstName} {request.lastName}</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-semibold">Passing Year / Department:</td>
                <td className="p-4">
                  {request.yearOfPassing} / {request.programmeName}
                </td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-semibold">Student ID:</td>
                <td className="p-4">{request.studentNumber}</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-semibold">CGPA:</td>
                <td className="p-4">{request.cgpa}</td>
              </tr>
              <tr>
                <td className="border-r p-4 font-semibold">Receiver Number / Email:</td>
                <td className="p-4">
                  <div>{request.contactNumber || "N/A"}</div>
                  <div>{request.receiverEmail || "N/A"}</div>
                </td>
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
                  className="text-blue-600 underline mb-2 block hover:text-blue-800"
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
            className="text-blue-600 underline mb-2 block hover:text-blue-800"
          >
            View Degree Certificate
          </a>
        )}
        {attachments.length === 0 && request.marksheetId && (
          <a
            href={verificationApi.getAttachmentUrl(id!, request.marksheetId)}
            target="_blank"
            rel="noreferrer"
            className="text-blue-600 underline mb-6 block hover:text-blue-800"
          >
            View Marksheet
          </a>
        )}

        {/* Upload Document */}
        <div className="form-section">
          <h3 className="subsection-title">Upload Additional Document:</h3>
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
              className="btn-md btn-primary"
            >
              Upload
            </button>
          </div>
        </div>

        {/* Approval Options */}
        <div className="form-section">
          <h3 className="subsection-title">Select Action:</h3>
          <div className="space-y-3">
            <div className="flex items-center p-3 border border-border rounded-sm hover:bg-accent/30 transition-colors cursor-pointer">
              <input
                type="radio"
                id="approved"
                name="approval"
                value="approved"
                checked={action === "approved"}
                onChange={() => setAction("approved")}
                className="mr-3 cursor-pointer"
              />
              <label htmlFor="approved" className="cursor-pointer font-medium flex-1">
                Approved - Generate Confirmation Document
              </label>
            </div>
            <div className="flex items-center p-3 border border-border rounded-sm hover:bg-accent/30 transition-colors cursor-pointer">
              <input
                type="radio"
                id="not_approved"
                name="approval"
                value="not_approved"
                checked={action === "not-approved"}
                onChange={() => setAction("not-approved")}
                className="mr-3 cursor-pointer"
              />
              <label htmlFor="not_approved" className="cursor-pointer font-medium flex-1">
                Not Approved - Generate Rejection Document
              </label>
            </div>
            <div className="flex items-center p-3 border border-border rounded-sm hover:bg-accent/30 transition-colors cursor-pointer">
              <input
                type="radio"
                id="forward"
                name="approval"
                value="forward"
                checked={action === "forward"}
                onChange={() => setAction("forward")}
                className="mr-3 cursor-pointer"
              />
              <label htmlFor="forward" className="cursor-pointer font-medium flex-1">
                Forward for review
              </label>
            </div>
          </div>
        </div>

        {/* Rejection Reason Section */}
        {action === "not-approved" && (
          <div className="form-section bg-destructive/5 border-destructive/20">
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

        {/* Forward Email Section */}
        {action === "forward" && (
          <div className="form-section bg-primary/5 border-primary/20">
            <label className="form-label">Email addresses (semicolon separated if multiple):</label>
            <textarea
              value={forwardEmails}
              onChange={(e) => setForwardEmails(e.target.value)}
              placeholder="reviewer1@nmims.edu; reviewer2@nmims.edu; reviewer3@nmims.edu"
              className="form-textarea"
              rows={3}
            />
            <p className="text-xs text-muted-foreground mt-2">
              Enter multiple email addresses separated by semicolons (;)
            </p>
          </div>
        )}

        {/* Submit Button */}
        <div className="flex justify-center pb-8">
          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="btn-lg btn-primary"
          >
            {submitting ? "Processing..." : "Submit"}
          </button>
        </div>

        {/* Note at bottom */}
        <p className="text-center text-sm text-gray-700 mt-6">
          Confirmation/Rejection documents are automatically generated with student details
        </p>
        <p className="text-center text-sm text-gray-600 mt-2">
          Student will receive approval/rejection document on their registered email ID
        </p>
      </main>

      <PortalFooter />
    </div>
  );
};

export default AdminVerificationPage;
