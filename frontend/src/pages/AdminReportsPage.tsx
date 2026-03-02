import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { FileDown } from "lucide-react";
import { toast } from "@/hooks/use-toast";
import BackButton from "@/components/BackButton";
import { adminApi } from "@/api/admin";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const AdminReportsPage = () => {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  // Filter state
  const [filterStatus, setFilterStatus] = useState("");
  const [filterFromDate, setFilterFromDate] = useState("");
  const [filterToDate, setFilterToDate] = useState("");

  useEffect(() => {
    fetchReports();
  }, []);

  const fetchReports = async () => {
    setLoading(true);
    try {
      const params: any = {};
      if (filterStatus) params.status = filterStatus;
      if (filterFromDate) params.fromDate = filterFromDate;
      if (filterToDate) params.toDate = filterToDate;

      const res = await adminApi.getReports(params);
      setReports(res.reports || res || []);
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message || "Failed to load reports",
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

  const handleFilter = () => {
    fetchReports();
  };

  const handleExportCSV = async () => {
    setExporting(true);
    try {
      const params: any = {};
      if (filterStatus) params.status = filterStatus;
      if (filterFromDate) params.fromDate = filterFromDate;
      if (filterToDate) params.toDate = filterToDate;

      const blob = await adminApi.exportReports(params);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "verification-reports.csv";
      link.click();
      URL.revokeObjectURL(url);

      toast({
        title: "Export Complete",
        description: "Report has been exported as CSV.",
      });
    } catch (err: any) {
      toast({
        title: "Export Failed",
        description: err.message || "Failed to export reports",
        variant: "destructive",
      });
    } finally {
      setExporting(false);
    }
  };

  const getStatusClass = (status: string) => {
    switch (status) {
      case "Completed":
      case "COMPLETED":
        return "status-completed";
      case "In Process":
      case "IN_PROCESS":
        return "status-inprocess";
      default:
        return "status-pending";
    }
  };

  const getStatusDisplay = (status: string) => {
    switch (status) {
      case "COMPLETED": return "Completed";
      case "IN_PROCESS": return "In Process";
      case "PENDING_PAYMENT_APPROVAL": return "Pending";
      case "PAYMENT_APPROVED": return "Payment Approved";
      case "REJECTED": return "Rejected";
      case "PAYMENT_REJECTED": return "Rejected";
      default: return status || "Pending";
    }
  };

  const formatDate = (dateString: string) => {
    if (!dateString || dateString === "-") return "-";
    const date = new Date(dateString);
    return date.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader
        showLogout
        userType="University Staff"
        onLogout={handleLogout}
      />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        <div className="mb-6">
          <BackButton label="Back to Dashboard" />
        </div>
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="page-title mb-0">Verification Reports</h2>
            <p className="text-sm text-muted-foreground">
              Complete verification history and statistics
            </p>
          </div>
          <div className="flex gap-3">
            <button
              onClick={handleExportCSV}
              disabled={exporting}
              className="btn-secondary inline-flex items-center gap-2"
            >
              <FileDown size={16} />
              {exporting ? "Exporting..." : "Export as CSV"}
            </button>
          </div>
        </div>

        {/* Filters */}
        <div className="form-section mb-6">
          <div className="flex gap-4 items-end flex-wrap">
            <div>
              <label className="form-label">Status</label>
              <select
                className="form-select"
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
              >
                <option value="">All</option>
                <option value="COMPLETED">Completed</option>
                <option value="IN_PROCESS">In Process</option>
                <option value="PENDING_PAYMENT_APPROVAL">Pending</option>
                <option value="REJECTED">Rejected</option>
              </select>
            </div>
            <div>
              <label className="form-label">From Date</label>
              <input
                type="date"
                className="form-input"
                value={filterFromDate}
                onChange={(e) => setFilterFromDate(e.target.value)}
              />
            </div>
            <div>
              <label className="form-label">To Date</label>
              <input
                type="date"
                className="form-input"
                value={filterToDate}
                onChange={(e) => setFilterToDate(e.target.value)}
              />
            </div>
            <button onClick={handleFilter} className="btn-primary">
              Apply Filters
            </button>
          </div>
        </div>

        {loading ? (
          <div className="text-center py-12 text-muted-foreground">
            Loading reports...
          </div>
        ) : (
          <div className="form-section p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="portal-table text-xs">
                <thead>
                  <tr>
                    <th>Date of Application</th>
                    <th>First Name</th>
                    <th>Last Name</th>
                    <th>Student SAP / Registration Number</th>
                    <th>Name of School</th>
                    <th>Campus Name</th>
                    <th>Programme Name</th>
                    <th>Year of Passing</th>
                    <th>CGPA</th>
                    <th>Institute</th>
                    <th>Requested By</th>
                    <th>Total Payment Received</th>
                    <th>Bank Details</th>
                    <th>Transaction ID</th>
                    <th>Application Status</th>
                    <th>Completion Date</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((report, index) => (
                    <tr key={report.id || index}>
                      <td className="font-medium">{formatDate(report.applicationDate || report.createdAt)}</td>
                      <td>{report.firstName || "-"}</td>
                      <td>{report.lastName || "-"}</td>
                      <td>{report.studentNumber || "-"}</td>
                      <td>{report.schoolName || "-"}</td>
                      <td>{report.campusName || "-"}</td>
                      <td>{report.programName || report.programmeName || "-"}</td>
                      <td>{report.yearOfPassing || "-"}</td>
                      <td>{report.cgpa || "-"}</td>
                      <td>{report.institute || "-"}</td>
                      <td>{report.requestedBy || report.requesterType || "-"}</td>
                      <td>Rs. {report.totalPaymentReceived ?? report.amountPayable ?? 0}/-</td>
                      <td>{report.bankDetails || "-"}</td>
                      <td>{report.transactionId || "-"}</td>
                      <td>{report.applicationStatus || "Pending"}</td>
                      <td>{formatDate(report.completionDate || "")}</td>
                      <td>
                        <span className={getStatusClass(report.status)}>
                          {getStatusDisplay(report.status)}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {reports.length === 0 && (
                    <tr>
                      <td colSpan={17} className="text-center py-8 text-muted-foreground">
                        No reports found
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div className="mt-6 flex justify-between items-center">
          <div className="text-sm text-muted-foreground">
            Total Records: {reports.length}
          </div>
          <button
            onClick={() => navigate("/admin/dashboard")}
            className="btn-secondary"
          >
            Back to Dashboard
          </button>
        </div>
      </main>

      <PortalFooter />
    </div>
  );
};

export default AdminReportsPage;
