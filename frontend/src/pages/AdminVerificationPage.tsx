import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { adminApi } from "@/api/admin";
import { verificationApi } from "@/api/verificationRequests";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import { formatDate as sharedFormatDate } from "@/lib/statusUtils";

const AdminVerificationPage = () => {
  const navigate = useNavigate();
  const { id } = useParams();
  const { logout } = useAuth();

  const [request, setRequest] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [action, setAction] = useState<"approved" | "not-approved" | "forward" | null>(null);
  const [forwardEmail, setForwardEmail] = useState<string>("");
  const [rejectionReason, setRejectionReason] = useState<string>("");
  const [approvalFile, setApprovalFile] = useState<File | null>(null);
  const [reviewerComment, setReviewerComment] = useState<string>("");
  const [submittingComment, setSubmittingComment] = useState(false);
  const [adminList, setAdminList] = useState<any[]>([]);
  const { user } = useAuth();

  useEffect(() => {
    if (!id) return;
    fetchRequest();
  }, [id]);

  useEffect(() => {
    if (action === "forward" && adminList.length === 0) {
      adminApi.getAdmins().then((res: any) => setAdminList(res.admins || [])).catch(() => {});
    }
  }, [action]);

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
        if (!forwardEmail.trim()) {
          toast({
            title: "Missing Email",
            description: "Please enter an email address to forward the request to.",
            variant: "destructive",
          });
          setSubmitting(false);
          return;
        }

        await adminApi.forwardForReview(id, { emails: [forwardEmail.trim()] });

        toast({
          title: "Forwarded for Review",
          description: `Request forwarded to ${forwardEmail.trim()}. They will receive a tracking link via email.`,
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
    return sharedFormatDate(dateStr);
  };

  const handleSubmitComment = async () => {
    if (!reviewerComment.trim()) {
      toast({ title: "Empty Comment", description: "Please enter a comment before submitting.", variant: "destructive" });
      return;
    }
    setSubmittingComment(true);
    try {
      await adminApi.submitReviewerComment(id!, reviewerComment.trim());
      toast({ title: "Comment Submitted", description: "Your review comment has been saved." });
      setReviewerComment("");
      fetchRequest();
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to submit comment", variant: "destructive" });
    } finally {
      setSubmittingComment(false);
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
        <h1 className="text-xl font-bold mb-4">Document Approval</h1>

        {/* Resubmission Banner */}
        {request.isResubmission && (
          <div className="mb-6 rounded-lg border border-orange-300 bg-orange-50 p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold bg-orange-200 text-orange-800 border border-orange-400">
                RESUBMITTED{request.resubmissionCount > 1 ? ` (${request.resubmissionCount}x)` : ""}
              </span>
              <span className="text-sm font-medium text-orange-800">This application was previously rejected and has been resubmitted.</span>
            </div>
            {request.previousRejectionReason && (
              <div className="mt-2 text-sm">
                <span className="font-semibold text-red-700">Previous Rejection Reason:</span>
                <span className="text-gray-700 ml-1">{request.previousRejectionReason}</span>
              </div>
            )}
            {request.resubmissionReason && (
              <div className="mt-1 text-sm">
                <span className="font-semibold text-orange-700">Applicant's Resubmission Note:</span>
                <span className="text-gray-700 ml-1">{request.resubmissionReason}</span>
              </div>
            )}
          </div>
        )}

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

        {/* Reviewer Comment Section — shown when request was forwarded */}
        {request.forwardedToAdminId && (
          <div className="mb-6">
            {/* Existing comment — visible to everyone */}
            {request.reviewerComment && (
              <div className="form-section border-l-4 border-l-blue-500 bg-blue-50 mb-4">
                <p className="font-semibold text-blue-800 mb-1">Reviewer Comment</p>
                <p className="text-sm text-gray-800">{request.reviewerComment}</p>
                <p className="text-xs text-muted-foreground mt-2">
                  — {request.reviewerCommentBy || "Reviewer"}
                  {request.reviewerCommentDate ? `, ${formatDate(request.reviewerCommentDate)}` : ""}
                </p>
              </div>
            )}

            {/* Input — only shown to the assigned reviewer */}
            {user?.id === request.forwardedToAdminId && (
              <div className="form-section border-l-4 border-l-primary">
                <label className="form-label font-semibold">
                  {request.reviewerComment ? "Update Your Review Comment:" : "Submit Review Comment:"}
                </label>
                <textarea
                  value={reviewerComment}
                  onChange={(e) => setReviewerComment(e.target.value)}
                  placeholder="Enter your verification notes, observations, or findings..."
                  className="form-textarea"
                  rows={4}
                />
                <p className="text-xs text-muted-foreground mt-1">
                  This comment will be visible to the admin who forwarded this request.
                </p>
                <button
                  onClick={handleSubmitComment}
                  disabled={submittingComment}
                  className="btn-primary mt-3"
                >
                  {submittingComment ? "Submitting..." : "Submit Comment"}
                </button>
              </div>
            )}
          </div>
        )}

        {/* Status Info for Completed/Rejected */}
        {request.status === "COMPLETED" && (
          <div className="form-section border-l-4 border-l-green-600 bg-green-50">
            <p className="font-semibold text-green-800">Completed</p>
            <p className="text-sm text-green-700 mt-1">
              This request has been approved and the verification document has been sent.
              {request.verificationDate && ` Verified on: ${formatDate(request.verificationDate)}`}
            </p>
          </div>
        )}

        {request.status === "REJECTED" && (
          <div className="form-section border-l-4 border-l-destructive bg-red-50">
            <p className="font-semibold text-red-800">Rejected</p>
            {request.rejectionReason && (
              <p className="text-sm text-red-700 mt-1"><strong>Reason:</strong> {request.rejectionReason}</p>
            )}
            {request.verificationDate && (
              <p className="text-sm text-red-700 mt-1"><strong>Rejected on:</strong> {formatDate(request.verificationDate)}</p>
            )}
          </div>
        )}

        {/* Re-upload option for completed/rejected requests */}
        {(request.status === "COMPLETED" || request.status === "REJECTED") && (
          <div className="form-section border-l-4 border-l-blue-500">
            <label className="form-label">Re-upload Verification Document (overwrites previous):</label>
            <input
              type="file"
              className="form-input"
              accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
              onChange={(e) => setApprovalFile(e.target.files?.[0] || null)}
            />
            {approvalFile && (
              <p className="text-xs text-muted-foreground mt-2">Selected: {approvalFile.name}</p>
            )}
            <div className="flex gap-2 mt-3">
              <button
                onClick={async () => {
                  if (!approvalFile || !id) return;
                  setSubmitting(true);
                  try {
                    const formData = new FormData();
                    formData.append("document", approvalFile);
                    await adminApi.approveVerification(id, formData);
                    toast({ title: "Document Re-uploaded", description: "Verification document has been updated and email sent." });
                    fetchRequest();
                    setApprovalFile(null);
                  } catch (err: any) {
                    toast({ title: "Error", description: err.message || "Failed to re-upload", variant: "destructive" });
                  } finally { setSubmitting(false); }
                }}
                disabled={!approvalFile || submitting}
                className="btn-primary btn-sm"
              >
                {submitting ? "Uploading..." : "Re-upload Document"}
              </button>
            </div>
          </div>
        )}

        {/* Approval Options — only show for non-completed/non-rejected */}
        {request.status !== "COMPLETED" && request.status !== "REJECTED" && (
          <>
            <div className="form-section">
              <div className="space-y-3">
                <div className="flex items-center">
                  <input type="radio" id="approved" name="approval" value="approved" checked={action === "approved"} onChange={() => setAction("approved")} className="mr-3" />
                  <label htmlFor="approved" className="cursor-pointer font-medium">Approved - Upload Verification Document</label>
                </div>
                <div className="flex items-center">
                  <input type="radio" id="not_approved" name="approval" value="not_approved" checked={action === "not-approved"} onChange={() => setAction("not-approved")} className="mr-3" />
                  <label htmlFor="not_approved" className="cursor-pointer font-medium">Not Approved - Generate Rejection Document</label>
                </div>
                <div className="flex items-center">
                  <input type="radio" id="forward" name="approval" value="forward" checked={action === "forward"} onChange={() => setAction("forward")} className="mr-3" />
                  <label htmlFor="forward" className="cursor-pointer font-medium">Forward for review</label>
                </div>
              </div>
            </div>

            {/* Approval File Upload Section */}
            {action === "approved" && (
              <div className="form-section border-l-4 border-l-green-600">
                <label className="form-label">Upload Verification Document:</label>
                <input type="file" className="form-input" accept=".pdf,.jpg,.jpeg,.png,.doc,.docx" onChange={(e) => setApprovalFile(e.target.files?.[0] || null)} />
                {approvalFile && <p className="text-xs text-muted-foreground mt-2">Selected: {approvalFile.name}</p>}
                <p className="text-xs text-muted-foreground mt-2">Upload the verification document. It will be shared with the applicant via email.</p>
              </div>
            )}

            {/* Rejection Reason Section */}
            {action === "not-approved" && (
              <div className="form-section border-l-4 border-l-destructive">
                <label className="form-label">Reason for Rejection:</label>
                <textarea value={rejectionReason} onChange={(e) => setRejectionReason(e.target.value)} placeholder="Enter reason for rejection (will appear on rejection document)..." className="form-textarea" rows={4} />
                <p className="text-xs text-muted-foreground mt-2">This reason will be included in the rejection document sent to the student.</p>
              </div>
            )}

            {/* Forward - Admin dropdown */}
            {action === "forward" && (
              <div className="form-section border-l-4 border-l-primary">
                <label className="form-label">Select Reviewer Admin:</label>
                <select
                  value={forwardEmail}
                  onChange={(e) => setForwardEmail(e.target.value)}
                  className="form-select"
                >
                  <option value="">— Select an admin —</option>
                  {adminList.filter((a) => a.id !== user?.id).map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.fullName || a.username}{a.email ? ` (${a.email})` : ""}
                    </option>
                  ))}
                </select>
                <p className="text-xs text-muted-foreground mt-2">
                  The selected admin will see this request in their Forwarded Requests tab and can add a reviewer comment.
                </p>
              </div>
            )}

            {/* Submit Button */}
            <div className="flex justify-center pb-8">
              <button onClick={handleSubmit} disabled={submitting} className="btn-primary px-12">
                {submitting ? "Processing..." : "Submit"}
              </button>
            </div>
          </>
        )}

        {/* Back to Dashboard */}
        <div className="flex justify-center pb-8">
          <button onClick={() => navigate("/admin/dashboard")} className="btn-secondary px-8">
            ← Back to Dashboard
          </button>
        </div>
      </main>

      <PortalFooter />
    </div>
  );
};

export default AdminVerificationPage;
