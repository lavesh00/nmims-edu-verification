import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Download } from "lucide-react";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";
import { TableSkeleton } from "@/components/LoadingSkeleton";
import EmptyState from "@/components/EmptyState";
import { formatDate as sharedFormatDate } from "@/lib/statusUtils";

const ThirdPartyDashboardPage = () => {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [applications, setApplications] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchApplications();
  }, []);

  const fetchApplications = async () => {
    setLoading(true);
    try {
      const res = await verificationApi.getMine();
      const paid = (res.requests || []).filter((r: any) => r.status !== "PENDING_PAYMENT");
      setApplications(paid);
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message || "Failed to load applications",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    logout();
    toast({
      title: "Logged Out",
      description: "You have been successfully logged out",
    });
    navigate("/");
  };

  const formatDate = sharedFormatDate;

  const handleDownloadInvoice = async (appId: string) => {
    try {
      const blob = await verificationApi.downloadInvoice(appId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `invoice-${appId.substring(0, 8)}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      toast({
        title: "Invoice Downloaded",
        description: `Invoice for ${appId.substring(0, 8).toUpperCase()} has been downloaded.`,
      });
    } catch (err: any) {
      toast({
        title: "Download Failed",
        description: err.message || "Could not download invoice",
        variant: "destructive",
      });
    }
  };

  const companyName = user?.companyName || user?.legalName || "Agency";

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType="Third Party"
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="page-title mb-0">Third Party Dashboard</h2>
            <p className="text-sm text-muted-foreground">
              Welcome, {companyName}
            </p>
          </div>
          <button
            onClick={() => navigate("/third-party/apply")}
            className="btn-primary"
          >
            + Apply for Verification
          </button>
        </div>

        {loading ? (
          <TableSkeleton rows={5} cols={11} />
        ) : applications.length === 0 ? (
          <EmptyState
            title="No applications found"
            description="Click 'Apply for Verification' to submit your first request."
            actionLabel="Apply for Verification"
            onAction={() => navigate("/third-party/apply")}
          />
        ) : (
          <div className="form-section p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="portal-table">
                <thead>
                  <tr>
                    <th>Application ID</th>
                    <th>Student Name</th>
                    <th>Student Number</th>
                    <th>Passing Year</th>
                    <th>Program</th>
                    <th>Stream</th>
                    <th>Semester</th>
                    <th>Document</th>
                    <th>Status</th>
                    <th>Requested Date</th>
                    <th>Invoice</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((app) => (
                    <tr key={app.id}>
                      <td className="font-medium">{app.id}</td>
                      <td>{app.firstName} {app.lastName}</td>
                      <td>{app.studentNumber || "-"}</td>
                      <td>{app.yearOfPassing || "-"}</td>
                      <td>{app.programmeName || "-"}</td>
                      <td>{app.stream || "-"}</td>
                      <td>{app.semester || "-"}</td>
                      <td>{app.requestType || "-"}</td>
                      <td>
                        <StatusBadge status={app.status} />
                        {app.status === "REJECTED" && app.rejectionReason && (
                          <p className="text-xs text-red-600 mt-1">{app.rejectionReason}</p>
                        )}
                      </td>
                      <td>{formatDate(app.createdAt)}</td>
                      <td>
                        <button
                          onClick={() => handleDownloadInvoice(app.id)}
                          className="text-primary hover:underline inline-flex items-center gap-1"
                        >
                          <Download size={14} />
                          Download
                        </button>
                      </td>
                      <td>
                        {app.status === "REJECTED" ? (
                          <button
                            onClick={() => navigate(`/resubmit?tracking=${app.trackingNumber}&email=${app.receiverEmail || ""}`)}
                            className="btn-primary btn-sm text-xs"
                          >
                            Resubmit
                          </button>
                        ) : app.status === "COMPLETED" ? (
                          <span className="text-xs text-green-600 font-medium">Completed</span>
                        ) : (
                          <button
                            onClick={() => {
                              sessionStorage.setItem("trackedRequest", JSON.stringify(app));
                              navigate("/track-status");
                            }}
                            className="btn-secondary btn-sm text-xs"
                          >
                            Track
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div className="mt-6 text-sm text-muted-foreground">
          Showing {applications.length} applications
        </div>
      </main>

      <PortalFooter />
    </div>
  );
};

export default ThirdPartyDashboardPage;
