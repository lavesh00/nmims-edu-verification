import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import { useDocumentViewer } from "@/hooks/useDocumentViewer";
import StatusBadge from "@/components/StatusBadge";

/** Human label for a submitted attachment. */
const attachmentLabel = (att: { fileCategory?: string; originalName?: string }) =>
  att.fileCategory === "degree_certificate" ? "Degree Certificate"
  : att.fileCategory === "marksheet" ? "Marksheet"
  : att.originalName || "Document";

const TrackStatusPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [request, setRequest] = useState<any>(null);
  const { viewDocument, viewerElement } = useDocumentViewer();
  const [loading, setLoading] = useState(true);
  const [reviewerComment, setReviewerComment] = useState("");
  const [submittingComment, setSubmittingComment] = useState(false);

  useEffect(() => {
    // Priority 1: Check URL query params (from email link)
    const trackingParam = searchParams.get("tracking");
    const emailParam = searchParams.get("email");

    if (trackingParam && emailParam) {
      const forwardTokenParam = searchParams.get("forward_token") || undefined;
      // Fetch from API using URL params
      verificationApi
        .track(trackingParam, emailParam, forwardTokenParam)
        .then((result) => {
          setRequest(result);
          // Also cache in sessionStorage for page refreshes
          sessionStorage.setItem("trackedRequest", JSON.stringify(result));
        })
        .catch((err) => {
          toast({
            title: "Not Found",
            description: err.message || "No application found with that tracking number and email.",
            variant: "destructive",
          });
        })
        .finally(() => setLoading(false));
      return;
    }

    // Priority 2: Check sessionStorage (from in-app navigation)
    const stored = sessionStorage.getItem("trackedRequest");
    if (stored) {
      setRequest(JSON.parse(stored));
      setLoading(false);
    } else {
      setLoading(false);
    }
  }, [searchParams]);

  // Use the email from URL params (works for both students and forwarded reviewers)
  const trackingEmail = searchParams.get("email") || request?.receiverEmail || "";
  const trackingId = searchParams.get("tracking") || request?.trackingNumber || "";
  // forward_token is included in reviewer email links; required when a token was issued
  const forwardToken = searchParams.get("forward_token") || "";

  // True when the current viewer is a forwarded reviewer (not the applicant)
  const isReviewer = !!(
    trackingEmail &&
    request?.forwardedTo &&
    (request.forwardedTo as string[]).some(
      (e) => e.toLowerCase() === trackingEmail.toLowerCase()
    )
  );

  const handleSubmitComment = async () => {
    if (!reviewerComment.trim()) {
      toast({ title: "Empty Comment", description: "Please enter a comment before submitting.", variant: "destructive" });
      return;
    }
    setSubmittingComment(true);
    try {
      const updated = await verificationApi.submitReviewerComment(trackingId, trackingEmail, reviewerComment.trim(), forwardToken);
      setRequest(updated);
      sessionStorage.setItem("trackedRequest", JSON.stringify(updated));
      setReviewerComment("");
      toast({ title: "Comment Submitted", description: "Your review comment has been saved." });
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to submit comment", variant: "destructive" });
    } finally {
      setSubmittingComment(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader />
        <main className="flex-1 flex items-center justify-center"><p>Loading...</p></main>
        <PortalFooter />
      </div>
    );
  }

  if (!request) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader />
        <main className="flex-1 flex items-center justify-center flex-col gap-4">
          <p className="text-muted-foreground">No application found. Please use the tracking link from your email.</p>
          <button onClick={() => navigate("/")} className="btn-primary">Go to Home</button>
        </main>
        <PortalFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-4xl mx-auto w-full px-6 py-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">Application Status</h1>
          <button onClick={() => navigate("/")} className="text-sm text-primary hover:underline">Back to Home</button>
        </div>

        {/* Tracking Number Banner */}
        {request.trackingNumber && (
          <div className="note-box mb-6">
            <p className="text-sm">Tracking Number: <span className="font-bold text-lg">{request.trackingNumber}</span></p>
            <p className="text-xs text-muted-foreground mt-1">Use the link from your email to check your status anytime.</p>
          </div>
        )}

        {/* Status */}
        <div className="mb-6">
          <StatusBadge status={request.status} />
        </div>

        {/* Application Details */}
        <div className="table-wrapper mb-6">
          <table className="portal-table">
            <tbody>
              <tr><td className="font-medium bg-muted/50 w-1/3">Student Name</td><td>{request.firstName} {request.lastName}</td></tr>
              <tr><td className="font-medium">SAP/Registration No.</td><td>{request.studentNumber}</td></tr>
              <tr><td className="font-medium">School</td><td>{request.schoolName || "-"}</td></tr>
              <tr><td className="font-medium">Campus</td><td>{request.campusName || "-"}</td></tr>
              <tr><td className="font-medium">Programme</td><td>{request.programmeName || "-"}</td></tr>
              <tr><td className="font-medium">Year of Passing</td><td>{request.yearOfPassing || "-"}</td></tr>
              <tr><td className="font-medium">CGPA</td><td>{request.cgpa || "-"}</td></tr>
              <tr><td className="font-medium">Request Type</td><td>{request.requestType}</td></tr>
              <tr><td className="font-medium">Amount Payable</td><td>Rs. {request.amountPayable}/-</td></tr>
              <tr><td className="font-medium">Email</td><td>{request.receiverEmail || "-"}</td></tr>
              <tr><td className="font-medium">Applied On</td><td>{request.createdAt ? new Date(request.createdAt).toLocaleDateString("en-IN") : "-"}</td></tr>
            </tbody>
          </table>
        </div>

        {/* Invoice / Bill Download */}
        {request.id && request.status !== "PENDING_PAYMENT" && (
          <div className="form-section mb-6">
            <h3 className="font-semibold mb-3">📄 Tax Invoice / Bill</h3>
            <p className="text-sm text-muted-foreground mb-3">View your tax invoice for this verification request. You can download it from the viewer.</p>
            <button
              type="button"
              onClick={() => viewDocument({
                title: "Tax Invoice",
                filename: `invoice-${request.id.substring(0, 8)}.pdf`,
                load: () => verificationApi.fetchInvoiceForTracking(request.id, trackingId, trackingEmail, forwardToken || undefined),
              })}
              className="btn-primary btn-sm"
            >
              View Invoice
            </button>
          </div>
        )}

        {/* Verification Documents (approval/rejection) */}
        {(request.approvedDocuments?.length > 0 || request.approvedDocument || request.rejectionDocument) && (
          <div className="form-section">
            <h3 className="font-semibold mb-3">Verification Documents</h3>
            <div className="flex flex-wrap gap-3">
              {/* Show ALL approved documents (admin-uploaded + auto-generated) */}
              {(request.approvedDocuments || (request.approvedDocument ? [request.approvedDocument] : [])).map((doc: any, idx: number) => (
                <button
                  key={doc.id}
                  type="button"
                  onClick={() => viewDocument({
                    title: request.approvedDocuments?.length > 1
                      ? `Verification Document ${idx + 1}`
                      : "Verification Confirmation",
                    filename: doc.originalName || "verification.pdf",
                    load: () => verificationApi.fetchAttachmentForTracking(request.id, doc.id, trackingId, trackingEmail, forwardToken || undefined),
                  })}
                  className="btn-success btn-sm"
                >
                  {request.approvedDocuments?.length > 1
                    ? `View Document ${idx + 1} — ${doc.originalName}`
                    : "View Verification Confirmation"}
                </button>
              ))}
              {request.rejectionDocument && (
                <button
                  type="button"
                  onClick={() => viewDocument({
                    title: "Rejection Letter",
                    filename: request.rejectionDocument.originalName || "rejection.pdf",
                    load: () => verificationApi.fetchAttachmentForTracking(request.id, request.rejectionDocument.id, trackingId, trackingEmail, forwardToken || undefined),
                  })}
                  className="btn-destructive btn-sm"
                >
                  View Rejection Letter
                </button>
              )}
            </div>
          </div>
        )}

        {/* Submitted Documents (student uploads) */}
        {request.attachments?.length > 0 && (
          <div className="form-section">
            <h3 className="font-semibold mb-3">Submitted Documents</h3>
            <div className="flex flex-wrap gap-3">
              {request.attachments.map((att: any) => (
                <button
                  key={att.id}
                  type="button"
                  onClick={() => viewDocument({
                    title: attachmentLabel(att),
                    filename: att.originalName || "document",
                    load: () => verificationApi.fetchAttachmentForTracking(
                      request.id, att.id, trackingId, trackingEmail, forwardToken || undefined,
                    ),
                  })}
                  className="btn-secondary btn-sm"
                >
                  {attachmentLabel(att)}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Reviewer Comment Section — only shown to forwarded reviewers */}
        {isReviewer && (
          <div className="form-section mt-6">
            <h3 className="font-semibold mb-3">Your Review Comment</h3>

            {/* Show existing comment */}
            {request.reviewerComment && (
              <div className="rounded-lg border border-blue-300 bg-blue-50 p-4 mb-4">
                <p className="text-sm font-medium text-blue-800 mb-1">Submitted comment:</p>
                <p className="text-sm text-gray-800">{request.reviewerComment}</p>
                <p className="text-xs text-muted-foreground mt-2">
                  — {request.reviewerCommentBy || trackingEmail}
                  {request.reviewerCommentDate ? `, ${new Date(request.reviewerCommentDate).toLocaleDateString("en-IN")}` : ""}
                </p>
              </div>
            )}

            <label className="form-label font-medium">
              {request.reviewerComment ? "Update your comment:" : "Add your review comment:"}
            </label>
            <textarea
              value={reviewerComment}
              onChange={(e) => setReviewerComment(e.target.value)}
              placeholder="Enter your verification notes, observations, or findings..."
              className="form-textarea"
              rows={4}
            />
            <p className="text-xs text-muted-foreground mt-1">
              Your comment will be visible to the NMIMS admin who forwarded this request.
            </p>
            <button
              onClick={handleSubmitComment}
              disabled={submittingComment}
              className="btn-primary mt-3"
            >
              {submittingComment ? "Submitting..." : request.reviewerComment ? "Update Comment" : "Submit Comment"}
            </button>
          </div>
        )}
      </main>
      <PortalFooter />
      {viewerElement}
    </div>
  );
};

export default TrackStatusPage;
