import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";

const TrackStatusPage = () => {
  const navigate = useNavigate();
  const [request, setRequest] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const stored = sessionStorage.getItem("trackedRequest");
    if (stored) {
      setRequest(JSON.parse(stored));
      setLoading(false);
    } else {
      setLoading(false);
      toast({ title: "Error", description: "No tracked request found. Please track from home page.", variant: "destructive" });
    }
  }, []);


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
          <p className="text-muted-foreground">No application found. Please track from the home page.</p>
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
            <p className="text-xs text-muted-foreground mt-1">Save this number to track your application later.</p>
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

        {/* Download Documents */}
        {(request.approvedDocument || request.rejectionDocument) && (
          <div className="form-section">
            <h3 className="font-semibold mb-3">Documents</h3>
            <div className="flex gap-4">
              {request.approvedDocument && (
                <a
                  href={verificationApi.getAttachmentUrl(request.id, request.approvedDocument.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-success btn-sm"
                >
                  Download Verification Confirmation
                </a>
              )}
              {request.rejectionDocument && (
                <a
                  href={verificationApi.getAttachmentUrl(request.id, request.rejectionDocument.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-destructive btn-sm"
                >
                  Download Rejection Letter
                </a>
              )}
            </div>
          </div>
        )}
      </main>
      <PortalFooter />
    </div>
  );
};

export default TrackStatusPage;
