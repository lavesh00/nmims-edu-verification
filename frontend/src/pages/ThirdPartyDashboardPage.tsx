import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Download } from "lucide-react";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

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
      setApplications(res.requests || []);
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

  const getStatusClass = (status: string) => {
    switch (status) {
      case "Completed":
      case "COMPLETED":
        return "status-completed";
      case "In Process":
      case "IN_PROCESS":
      case "PAYMENT_APPROVED":
        return "status-inprocess";
      default:
        return "status-pending";
    }
  };

  const getStatusDisplay = (status: string) => {
    switch (status) {
      case "COMPLETED": return "Completed";
      case "IN_PROCESS": return "In Process";
      case "PAYMENT_APPROVED": return "In Process";
      case "PENDING_PAYMENT_APPROVAL": return "Pending";
      case "PAYMENT_REJECTED": return "Rejected";
      case "REJECTED": return "Rejected";
      default: return status || "Pending";
    }
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return "-";
    const date = new Date(dateString);
    return date.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  };

  const handleDownloadInvoice = async (appId: string) => {
    try {
      const blob = await verificationApi.downloadInvoice(appId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `invoice-${appId.substring(0, 8)}.html`;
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
          <div className="form-section p-8 text-center text-muted-foreground">
            Loading applications...
          </div>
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
                        <span className={getStatusClass(app.status)}>
                          {getStatusDisplay(app.status)}
                        </span>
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
                    </tr>
                  ))}
                  {applications.length === 0 && (
                    <tr>
                      <td colSpan={11} className="text-center py-8 text-muted-foreground">
                        No applications found. Click "Apply for Verification" to submit your first request.
                      </td>
                    </tr>
                  )}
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
