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
        <div className="border rounded-lg mb-8 overflow-hidden">
          <table className="w-full border-collapse">
            <tbody>
              <tr className="border-b">
                <td className="border-r p-4 font-medium bg-gray-50 w-1/3">
                  Document request details:
                </td>
                <td className="p-4">Education Verification Confirmation</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-medium">Name:</td>
                <td className="p-4">{request.firstName} {request.lastName}</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-medium">Passing Year / Department:</td>
                <td className="p-4">
                  {request.yearOfPassing} / {request.programName || request.programmeName}
                </td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-medium">Student ID:</td>
                <td className="p-4">{request.studentNumber}</td>
              </tr>
              <tr className="border-b">
                <td className="border-r p-4 font-medium">CGPA:</td>
                <td className="p-4">{request.cgpa}</td>
              </tr>
              <tr>
                <td className="border-r p-4 font-medium">Receiver Number / Email:</td>
                <td className="p-4">
                  <div>{request.receiverNumber || "N/A"}</div>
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
                  View {att.label || att.fileName || att.type || "Document"}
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
        <div className="border rounded-lg p-6 mb-8 bg-gray-50">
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
              className="bg-blue-500 text-white px-4 py-2 rounded text-sm hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Upload
            </button>
          </div>
        </div>

        {/* Approval Options */}
        <div className="border rounded-lg p-6 mb-8 bg-gray-50">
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
          <div className="border rounded-lg p-6 bg-red-50 mb-8">
            <label className="block font-medium mb-3">Reason for Rejection:</label>
            <textarea
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              placeholder="Enter reason for rejection (will appear on rejection document)..."
              className="w-full border rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
              rows={4}
            />
            <p className="text-xs text-gray-600 mt-2">
              This reason will be included in the rejection document sent to the student.
            </p>
          </div>
        )}

        {/* Forward Email Section */}
        {action === "forward" && (
          <div className="border rounded-lg p-6 bg-blue-50 mb-8">
            <label className="block font-medium mb-2">Email addresses (semicolon separated if multiple):</label>
            <textarea
              value={forwardEmails}
              onChange={(e) => setForwardEmails(e.target.value)}
              placeholder="reviewer1@nmims.edu; reviewer2@nmims.edu; reviewer3@nmims.edu"
              className="w-full border rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              rows={3}
            />
            <p className="text-xs text-gray-600 mt-2">
              Enter multiple email addresses separated by semicolons (;)
            </p>
          </div>
        )}

        {/* Submit Button */}
        <div className="flex justify-center pb-8">
          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="bg-orange-500 text-white px-12 py-2 rounded font-medium hover:bg-orange-600 disabled:opacity-50 disabled:cursor-not-allowed"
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
