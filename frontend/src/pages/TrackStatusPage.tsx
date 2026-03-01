import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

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

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "COMPLETED": return "bg-green-100 text-green-800";
      case "REJECTED":
      case "PAYMENT_REJECTED": return "bg-red-100 text-red-800";
      case "PAYMENT_APPROVED": return "bg-indigo-100 text-indigo-800";
      case "IN_PROCESS": return "bg-yellow-100 text-yellow-800";
      case "PENDING_PAYMENT_APPROVAL": return "bg-orange-100 text-orange-800";
      default: return "bg-blue-100 text-blue-800";
    }
  };

  const getStatusDisplay = (status: string) => {
    switch (status) {
      case "PENDING_PAYMENT": return "Pending Payment";
      case "PENDING_PAYMENT_APPROVAL": return "Payment Under Review";
      case "PAYMENT_APPROVED": return "Payment Approved - Verification In Progress";
      case "PAYMENT_REJECTED": return "Payment Rejected";
      case "IN_PROCESS": return "Under Review";
      case "COMPLETED": return "Verification Completed";
      case "REJECTED": return "Rejected";
      default: return status || "Pending";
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
          <p className="text-gray-500">No application found. Please track from the home page.</p>
          <button onClick={() => navigate("/")} className="bg-primary text-white px-6 py-2 rounded">Go to Home</button>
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
          <div className="bg-blue-50 border-l-4 border-blue-500 p-4 mb-6">
            <p className="text-sm text-blue-700">Tracking Number: <span className="font-bold text-lg">{request.trackingNumber}</span></p>
            <p className="text-xs text-blue-600 mt-1">Save this number to track your application later.</p>
          </div>
        )}

        {/* Status */}
        <div className="mb-6">
          <span className={`px-4 py-2 rounded text-sm font-semibold ${getStatusBadge(request.status)}`}>
            {getStatusDisplay(request.status)}
          </span>
        </div>

        {/* Application Details */}
        <div className="border rounded-lg overflow-hidden mb-6">
          <table className="w-full">
            <tbody>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm w-1/3">Student Name</td><td className="px-4 py-3 text-sm">{request.firstName} {request.lastName}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">SAP/Registration No.</td><td className="px-4 py-3 text-sm">{request.studentNumber}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">School</td><td className="px-4 py-3 text-sm">{request.schoolName || "-"}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Campus</td><td className="px-4 py-3 text-sm">{request.campusName || "-"}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Programme</td><td className="px-4 py-3 text-sm">{request.programmeName || "-"}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Year of Passing</td><td className="px-4 py-3 text-sm">{request.yearOfPassing || "-"}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">CGPA</td><td className="px-4 py-3 text-sm">{request.cgpa || "-"}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Request Type</td><td className="px-4 py-3 text-sm">{request.requestType}</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Amount Payable</td><td className="px-4 py-3 text-sm">Rs. {request.amountPayable}/-</td></tr>
              <tr className="border-b"><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Email</td><td className="px-4 py-3 text-sm">{request.receiverEmail || "-"}</td></tr>
              <tr><td className="px-4 py-3 bg-gray-50 font-medium text-sm">Applied On</td><td className="px-4 py-3 text-sm">{request.createdAt ? new Date(request.createdAt).toLocaleDateString("en-IN") : "-"}</td></tr>
            </tbody>
          </table>
        </div>

        {/* Download Documents */}
        {(request.approvedDocument || request.rejectionDocument) && (
          <div className="border rounded-lg p-4">
            <h3 className="font-semibold mb-3">Documents</h3>
            <div className="flex gap-4">
              {request.approvedDocument && (
                <a
                  href={verificationApi.getAttachmentUrl(request.id, request.approvedDocument.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="bg-green-500 text-white px-4 py-2 rounded text-sm hover:bg-green-600"
                >
                  Download Verification Confirmation
                </a>
              )}
              {request.rejectionDocument && (
                <a
                  href={verificationApi.getAttachmentUrl(request.id, request.rejectionDocument.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="bg-red-500 text-white px-4 py-2 rounded text-sm hover:bg-red-600"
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
