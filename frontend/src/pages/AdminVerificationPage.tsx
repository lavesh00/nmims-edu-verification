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
                <td className="font-medium">Name:</td>
                <td>{request.firstName} {request.lastName}</td>
              </tr>
              <tr>
                <td className="font-medium">Passing Year / Department:</td>
                <td>
                  {request.yearOfPassing} / {request.programmeName}
                </td>
              </tr>
              <tr>
                <td className="font-medium">Student ID:</td>
                <td>{request.studentNumber}</td>
              </tr>
              <tr>
                <td className="font-medium">CGPA:</td>
                <td>{request.cgpa}</td>
              </tr>
              <tr>
                <td className="font-medium">Receiver Number / Email:</td>
                <td>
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
                Approved - Generate Confirmation Document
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

        {/* Forward Email Section */}
        {action === "forward" && (
          <div className="form-section border-l-4 border-l-primary">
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
            className="btn-primary px-12"
          >
            {submitting ? "Processing..." : "Submit"}
          </button>
        </div>

        {/* Note at bottom */}
        <p className="text-center text-sm text-muted-foreground mt-6">
          Confirmation/Rejection documents are automatically generated with student details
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
