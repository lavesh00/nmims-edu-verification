import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";
import { TableSkeleton } from "@/components/LoadingSkeleton";
import EmptyState from "@/components/EmptyState";
import { formatDate } from "@/lib/statusUtils";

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
        const paid = (data.requests || []).filter((r: any) => r.status !== "PENDING_PAYMENT");
        setUserRequests(paid);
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
    toast({ title: "Logged Out", description: "You have been successfully logged out" });
    navigate("/");
  };

  const handleDownloadAttachment = async (requestId: string, attachmentId: string, filename: string) => {
    try {
      const blob = await verificationApi.downloadAttachment(requestId, attachmentId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename || "document";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err: any) {
      toast({ title: "Download Failed", description: err.message || "Could not download file", variant: "destructive" });
    }
  };

  const handleDownloadInvoice = async (requestId: string) => {
    try {
      const blob = await verificationApi.downloadInvoice(requestId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `invoice-${requestId.substring(0, 8)}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      toast({ title: "Invoice Downloaded", description: "Invoice has been downloaded successfully." });
    } catch (err: any) {
      toast({ title: "Download Failed", description: err.message || "Could not download invoice", variant: "destructive" });
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader showLogout userType={user?.userType || "User"} onLogout={handleLogout} />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        <div className="flex items-center justify-between mb-8">
          <h1 className="page-title mb-0 border-0 pb-0">Document Verification</h1>
          <button onClick={() => navigate("/verify-document")} className="btn-primary">
            Apply for Verification
          </button>
        </div>

        {loading && <TableSkeleton rows={5} cols={8} />}

        {!loading && userRequests.length === 0 && (
          <EmptyState
            title="No verification requests found"
            description="Get started by submitting your first verification application."
            actionLabel="Apply for Verification"
            onAction={() => navigate("/verify-document")}
          />
        )}

        {!loading && userRequests.length > 0 && (
          <div className="table-wrapper">
            <table className="portal-table">
              <thead>
                <tr>
                  <th>S.No</th>
                  <th>Name</th>
                  <th>Student No.</th>
                  <th>Passing Year</th>
                  <th>Program</th>
                  <th>Stream</th>
                  <th>Semester</th>
                  <th>Status</th>
                  <th>Requested Date</th>
                  <th>Verified Doc</th>
                  <th>Invoice</th>
                </tr>
              </thead>
              <tbody>
                {userRequests.map((req, index) => (
                  <tr key={req.id}>
                    <td>{String(index + 1).padStart(3, "0")}</td>
                    <td className="font-medium">{req.firstName} {req.lastName}</td>
                    <td>{req.studentNumber}</td>
                    <td>{req.yearOfPassing}</td>
                    <td>{req.programmeName}</td>
                    <td>{req.stream}</td>
                    <td>{req.semester}</td>
                    <td><StatusBadge status={req.status} /></td>
                    <td>{formatDate(req.createdAt)}</td>
                    <td>
                      {req.approvedDocument ? (
                        <button
                          onClick={() => handleDownloadAttachment(req.id, req.approvedDocument.id, req.approvedDocument.originalName || "confirmation")}
                          className="text-success underline hover:opacity-80 font-medium text-xs"
                        >
                          Confirmation
                        </button>
                      ) : req.rejectionDocument ? (
                        <button
                          onClick={() => handleDownloadAttachment(req.id, req.rejectionDocument.id, req.rejectionDocument.originalName || "rejection")}
                          className="text-destructive underline hover:opacity-80 font-medium text-xs"
                        >
                          Rejection
                        </button>
                      ) : (
                        <span className="text-muted-foreground text-xs">Pending</span>
                      )}
                    </td>
                    <td>
                      <button
                        onClick={() => handleDownloadInvoice(req.id)}
                        className="btn-primary btn-sm"
                      >
                        Download
                      </button>
                    </td>
                  </tr>
                ))}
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
