import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { verificationApi } from "@/api/verificationRequests";
import { Skeleton } from "@/components/ui/skeleton";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const UserDashboardPage = () => {
  const navigate = useNavigate();
  const { user, logout: authLogout } = useAuth();
  const [userRequests, setUserRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchRequests = async () => {
      setLoading(true);
      try {
        const data = await verificationApi.getMine();
        setUserRequests(data.requests || []);
      } catch (err: any) {
        toast({
          title: "Error",
          description: err.message || "Could not load verification requests",
          variant: "destructive",
        });
      } finally {
        setLoading(false);
      }
    };
    fetchRequests();
  }, []);

  const handleLogout = () => {
    authLogout();
    toast({
      title: "Logged Out",
      description: "You have been successfully logged out",
    });
    navigate("/");
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "COMPLETED":
        return "bg-green-100 text-green-800";
      case "REJECTED":
      case "PAYMENT_REJECTED":
        return "bg-red-100 text-red-800";
      case "PAYMENT_APPROVED":
        return "bg-indigo-100 text-indigo-800";
      case "IN_PROCESS":
        return "bg-yellow-100 text-yellow-800";
      case "PENDING_PAYMENT_APPROVAL":
        return "bg-orange-100 text-orange-800";
      default:
        return "bg-blue-100 text-blue-800";
    }
  };

  const getStatusDisplay = (status: string) => {
    switch (status) {
      case "PENDING_PAYMENT_APPROVAL":
        return "Payment Pending";
      case "PAYMENT_APPROVED":
        return "Payment Approved";
      case "PAYMENT_REJECTED":
        return "Rejected";
      case "IN_PROCESS":
        return "In Review";
      case "COMPLETED":
        return "Completed";
      default:
        return status || "Pending";
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  };

  // Loading skeleton component
  const TableSkeleton = ({ rows = 5 }: { rows?: number }) => (
    <div className="space-y-2">
      {[...Array(rows)].map((_, i) => (
        <div key={i} className="flex gap-4 p-3">
          {[...Array(12)].map((_, j) => (
            <Skeleton key={j} className="h-6 flex-1 rounded-sm" />
          ))}
        </div>
      ))}
    </div>
  );

  const handleDownloadInvoice = async (requestId: string) => {
    try {
      const blob = await verificationApi.downloadInvoice(requestId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `invoice-${requestId.substring(0, 8)}.html`;
      link.click();
      URL.revokeObjectURL(url);
      toast({
        title: "Invoice Downloaded",
        description: "Invoice has been downloaded successfully.",
      });
    } catch (err: any) {
      toast({
        title: "Download Failed",
        description: err.message || "Could not download invoice",
        variant: "destructive",
      });
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType={user?.userType || "User"}
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        {/* Header with title and button */}
        <div className="flex items-center justify-between mb-8">
          <h1 className="page-title">Document Verification</h1>
          <button
            onClick={() => navigate("/verify-document")}
            className="btn-md btn-primary"
          >
            Apply for Verification
          </button>
        </div>

        {/* Loading state */}
        {loading && (
          <div className="bg-white border border-border rounded-sm p-4">
            <TableSkeleton rows={5} />
          </div>
        )}

        {/* Main Table */}
        {!loading && (
          <div className="overflow-x-auto border border-border rounded-sm">
            <table className="portal-table">
              <thead>
                <tr className="bg-blue-100">
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Application Id</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Name</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Student No.</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Passing Year</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Program</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Stream</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Semester</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Document</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Status</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Requested Date</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Verified Doc</th>
                  <th className="border px-4 py-2 text-left text-sm font-semibold">Download Invoice</th>
                </tr>
              </thead>
              <tbody>
                {userRequests.length > 0 ? (
                  userRequests.map((req, index) => (
                    <tr key={req.id} className="border-b hover:bg-gray-50">
                      <td className="border px-4 py-3 text-sm">{String(index + 1).padStart(3, "0")}</td>
                      <td className="border px-4 py-3 text-sm font-medium">{req.firstName} {req.lastName}</td>
                      <td className="border px-4 py-3 text-sm">{req.studentNumber}</td>
                      <td className="border px-4 py-3 text-sm">{req.yearOfPassing}</td>
                      <td className="border px-4 py-3 text-sm">{req.programmeName}</td>
                      <td className="border px-4 py-3 text-sm">{req.stream}</td>
                      <td className="border px-4 py-3 text-sm">{req.semester}</td>
                      <td className="border px-4 py-3 text-sm">
                        {req.attachments && req.attachments.length > 0 ? "Grade Sheet/Degree" : "-"}
                      </td>
                      <td className="border px-4 py-3 text-sm">
                        <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusBadge(req.status)}`}>
                          {getStatusDisplay(req.status)}
                        </span>
                      </td>
                      <td className="border px-4 py-3 text-sm">{formatDate(req.createdAt)}</td>
                      <td className="border px-4 py-3 text-sm">
                        {req.approvedDocument ? (
                          <a
                            href={verificationApi.getAttachmentUrl(req.id, req.approvedDocument.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-green-600 underline hover:text-green-800 font-medium text-xs"
                            title={`Download: ${req.approvedDocument.name}`}
                          >
                            ✓ Confirmation
                          </a>
                        ) : req.rejectionDocument ? (
                          <a
                            href={verificationApi.getAttachmentUrl(req.id, req.rejectionDocument.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-red-600 underline hover:text-red-800 font-medium text-xs"
                            title={`Download: ${req.rejectionDocument.name}`}
                          >
                            ✗ Rejection
                          </a>
                        ) : (
                          <span className="text-gray-400 text-xs">Pending</span>
                        )}
                      </td>
                      <td className="border px-4 py-3 text-sm">
                        <button
                          onClick={() => handleDownloadInvoice(req.id)}
                          className="btn-sm btn-secondary"
                        >
                          Download
                        </button>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={12} className="border px-4 py-8 text-center text-gray-500">
                      No verification requests found. Click "Apply for Verification" to get started.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </main>

      <PortalFooter />
    </div>
  );
};

export default UserDashboardPage;
