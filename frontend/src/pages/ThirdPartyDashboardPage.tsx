import { useState, useEffect, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { Download, User, BarChart3, FileText, FilePen } from "lucide-react";
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from "recharts";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import { verificationApi } from "@/api/verificationRequests";
import { authApi } from "@/api/auth";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";
import { TableSkeleton } from "@/components/LoadingSkeleton";
import EmptyState from "@/components/EmptyState";
import { useDocumentViewer } from "@/hooks/useDocumentViewer";
import { formatDate as sharedFormatDate } from "@/lib/statusUtils";

type TabKey = "overview" | "applications" | "drafts" | "profile";

const STATUS_COLORS: Record<string, string> = {
  COMPLETED: "#22c55e",
  PAYMENT_APPROVED: "#f59e0b",
  REJECTED: "#ef4444",
  IN_PROCESS: "#3b82f6",
};

const STATUS_LABELS: Record<string, string> = {
  COMPLETED: "Completed",
  PAYMENT_APPROVED: "Pending Review",
  REJECTED: "Rejected",
  IN_PROCESS: "In Process",
};

const ThirdPartyDashboardPage = () => {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [applications, setApplications] = useState<any[]>([]);
  const { viewDocument, viewerElement } = useDocumentViewer();
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [profile, setProfile] = useState<any>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [draftsLoading, setDraftsLoading] = useState(false);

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
      toast({ title: "Error", description: err.message || "Failed to load applications", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  const fetchProfile = async () => {
    if (profile) return;
    setProfileLoading(true);
    try {
      const data = await authApi.getMe();
      setProfile(data);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load profile", variant: "destructive" });
    } finally {
      setProfileLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === "profile") fetchProfile();
    if (activeTab === "drafts") fetchDrafts();
  }, [activeTab]);

  const fetchDrafts = async () => {
    setDraftsLoading(true);
    try {
      const res = await verificationApi.getDrafts();
      setDrafts(res.drafts || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load drafts", variant: "destructive" });
    } finally {
      setDraftsLoading(false);
    }
  };

  const handleDeleteDraft = async (id: string) => {
    try {
      await verificationApi.deleteDraft(id);
      setDrafts(prev => prev.filter(d => d.id !== id));
      toast({ title: "Draft Deleted" });
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to delete draft", variant: "destructive" });
    }
  };

  const handleLogout = () => {
    logout();
    toast({ title: "Logged Out", description: "You have been successfully logged out" });
    navigate("/");
  };

  const formatDate = sharedFormatDate;

  const handleViewInvoice = (appId: string) => {
    viewDocument({
      title: "Tax Invoice",
      filename: `invoice-${appId.substring(0, 8)}.pdf`,
      load: () => verificationApi.downloadInvoice(appId),
    });
  };

  const handleViewDocument = (appId: string, doc: { id: string; originalName?: string }, title: string) => {
    viewDocument({
      title,
      filename: doc.originalName || "document.pdf",
      load: () => verificationApi.downloadAttachment(appId, doc.id),
    });
  };

  // --- Analytics computed from applications ---
  const stats = useMemo(() => {
    const total = applications.length;
    const completed = applications.filter(a => a.status === "COMPLETED").length;
    const pending = applications.filter(a => a.status === "PAYMENT_APPROVED").length;
    const rejected = applications.filter(a => a.status === "REJECTED").length;
    const inProcess = applications.filter(a => a.status === "IN_PROCESS").length;
    return { total, completed, pending, rejected, inProcess };
  }, [applications]);

  const pieData = useMemo(() => {
    const counts: Record<string, number> = {};
    applications.forEach(a => {
      if (a.status !== "PENDING_PAYMENT") {
        counts[a.status] = (counts[a.status] || 0) + 1;
      }
    });
    return Object.entries(counts).map(([status, count]) => ({
      name: STATUS_LABELS[status] || status,
      value: count,
      color: STATUS_COLORS[status] || "#94a3b8",
    }));
  }, [applications]);

  const monthlyData = useMemo(() => {
    const months: Record<string, number> = {};
    applications.forEach(a => {
      if (a.createdAt) {
        const d = new Date(a.createdAt);
        const key = `${d.toLocaleString("default", { month: "short" })} ${d.getFullYear()}`;
        months[key] = (months[key] || 0) + 1;
      }
    });
    return Object.entries(months)
      .slice(-6)
      .map(([month, count]) => ({ month, count }));
  }, [applications]);

  const companyName = user?.companyName || user?.legalName || "Agency";

  const tabs: { key: TabKey; label: string; icon: React.ReactNode }[] = [
    { key: "overview", label: "Overview", icon: <BarChart3 size={16} /> },
    { key: "applications", label: "Applications", icon: <FileText size={16} /> },
    { key: "drafts", label: "Drafts", icon: <FilePen size={16} /> },
    { key: "profile", label: "Profile", icon: <User size={16} /> },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader showLogout userType="Third Party" onLogout={handleLogout} />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        {/* Header */}
        <div className="flex justify-between items-center mb-6">
          <div>
            <h2 className="page-title mb-0">Third Party Dashboard</h2>
            <p className="text-sm text-muted-foreground">Welcome, {companyName}</p>
          </div>
          <button onClick={() => navigate("/third-party/apply")} className="btn-primary">
            + Apply for Verification
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 mb-6 border-b">
          {tabs.map(tab => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.key
                  ? "border-[#8B0000] text-[#8B0000]"
                  : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        {activeTab === "overview" && (
          <OverviewTab
            stats={stats}
            pieData={pieData}
            monthlyData={monthlyData}
            loading={loading}
            applications={applications}
          />
        )}

        {activeTab === "applications" && (
          <ApplicationsTab
            applications={applications}
            loading={loading}
            formatDate={formatDate}
            handleViewInvoice={handleViewInvoice}
            handleViewDocument={handleViewDocument}
            navigate={navigate}
          />
        )}

        {activeTab === "drafts" && (
          <DraftsTab
            drafts={drafts}
            loading={draftsLoading}
            formatDate={formatDate}
            navigate={navigate}
            onDelete={handleDeleteDraft}
          />
        )}

        {activeTab === "profile" && (
          <ProfileTab profile={profile} loading={profileLoading} />
        )}
      </main>

      <PortalFooter />
      {viewerElement}
    </div>
  );
};

// ─── Overview Tab ────────────────────────────────────────────

const KPICard = ({ label, value, color }: { label: string; value: number | string; color: string }) => (
  <div className="bg-white rounded-lg shadow-sm border p-5 relative overflow-hidden">
    <div className="absolute left-0 top-0 bottom-0 w-1" style={{ backgroundColor: color }} />
    <div className="ml-2">
      <p className="text-sm text-gray-500 mb-1">{label}</p>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
    </div>
  </div>
);

interface OverviewProps {
  stats: { total: number; completed: number; pending: number; rejected: number; inProcess: number };
  pieData: { name: string; value: number; color: string }[];
  monthlyData: { month: string; count: number }[];
  loading: boolean;
  applications: any[];
}

const OverviewTab = ({ stats, pieData, monthlyData, loading, applications }: OverviewProps) => {
  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map(i => (
            <div key={i} className="bg-white rounded-lg shadow-sm border p-6 animate-pulse">
              <div className="h-4 bg-gray-200 rounded w-24 mb-3" />
              <div className="h-8 bg-gray-200 rounded w-16" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Recent applications (last 5)
  const recent = applications.slice(0, 5);

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        <KPICard label="Total Requests" value={stats.total} color="#8B0000" />
        <KPICard label="Completed" value={stats.completed} color="#22c55e" />
        <KPICard label="Pending Review" value={stats.pending} color="#f59e0b" />
        <KPICard label="In Process" value={stats.inProcess} color="#3b82f6" />
        <KPICard label="Rejected" value={stats.rejected} color="#ef4444" />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Status Distribution */}
        <div className="bg-white rounded-lg shadow-sm border p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Status Distribution</h3>
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={pieData}
                  cx="50%"
                  cy="50%"
                  outerRadius={90}
                  dataKey="value"
                  label={({ name, value, percent }) =>
                    `${name}: ${value} (${(percent * 100).toFixed(0)}%)`
                  }
                  labelLine
                >
                  {pieData.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Legend />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[260px] flex items-center justify-center text-gray-400">
              No applications yet
            </div>
          )}
        </div>

        {/* Monthly Submissions */}
        <div className="bg-white rounded-lg shadow-sm border p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Monthly Submissions</h3>
          {monthlyData.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={monthlyData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#8B0000" radius={[4, 4, 0, 0]} name="Submissions" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[260px] flex items-center justify-center text-gray-400">
              No data available
            </div>
          )}
        </div>
      </div>

      {/* Recent Applications */}
      {recent.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Recent Applications</h3>
          <div className="overflow-x-auto">
            <table className="portal-table">
              <thead>
                <tr>
                  <th>Student Name</th>
                  <th>Student Number</th>
                  <th>Programme</th>
                  <th>Status</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {recent.map(app => (
                  <tr key={app.id}>
                    <td className="font-medium">{app.firstName} {app.lastName}</td>
                    <td>{app.studentNumber || "-"}</td>
                    <td>{app.programmeName || "-"}</td>
                    <td><StatusBadge status={app.status} /></td>
                    <td>{sharedFormatDate(app.createdAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

// ─── Drafts Tab ──────────────────────────────────────────────

interface DraftsProps {
  drafts: any[];
  loading: boolean;
  formatDate: (d: string) => string;
  navigate: ReturnType<typeof useNavigate>;
  onDelete: (id: string) => void;
}

const DraftsTab = ({ drafts, loading, formatDate, navigate, onDelete }: DraftsProps) => {
  if (loading) return <TableSkeleton rows={3} cols={6} />;

  if (drafts.length === 0) {
    return (
      <EmptyState
        title="No saved drafts"
        description="Save a draft while filling an application to continue it later."
        actionLabel="Start New Application"
        onAction={() => navigate("/third-party/apply")}
      />
    );
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">{drafts.length} saved draft{drafts.length !== 1 ? "s" : ""} — click Resume to continue filling</p>
      <div className="form-section p-0 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="portal-table">
            <thead>
              <tr>
                <th>Student Name</th>
                <th>Student Number</th>
                <th>Programme</th>
                <th>Year</th>
                <th>Last Saved</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {drafts.map((draft) => (
                <tr key={draft.id}>
                  <td className="font-medium">
                    {draft.firstName || draft.lastName
                      ? `${draft.firstName || ""} ${draft.lastName || ""}`.trim()
                      : <span className="text-muted-foreground italic">Not filled</span>}
                  </td>
                  <td>{draft.studentNumber || <span className="text-muted-foreground">—</span>}</td>
                  <td>{draft.programmeName || <span className="text-muted-foreground">—</span>}</td>
                  <td>{draft.yearOfPassing || <span className="text-muted-foreground">—</span>}</td>
                  <td>{formatDate(draft.updatedAt || draft.createdAt)}</td>
                  <td className="space-x-2">
                    <button
                      onClick={() => navigate(`/third-party/apply?draft=${draft.id}`)}
                      className="btn-primary btn-sm"
                    >
                      Resume
                    </button>
                    <button
                      onClick={() => onDelete(draft.id)}
                      className="btn-secondary btn-sm text-red-600 hover:bg-red-50"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

// ─── Applications Tab ────────────────────────────────────────

interface ApplicationsProps {
  applications: any[];
  loading: boolean;
  formatDate: (d: string) => string;
  handleViewInvoice: (id: string) => void;
  handleViewDocument: (id: string, doc: { id: string; originalName?: string }, title: string) => void;
  navigate: ReturnType<typeof useNavigate>;
}

const ApplicationsTab = ({ applications, loading, formatDate, handleViewInvoice, handleViewDocument, navigate }: ApplicationsProps) => {
  if (loading) return <TableSkeleton rows={5} cols={11} />;

  if (applications.length === 0) {
    return (
      <EmptyState
        title="No applications found"
        description="Click 'Apply for Verification' to submit your first request."
        actionLabel="Apply for Verification"
        onAction={() => navigate("/third-party/apply")}
      />
    );
  }

  return (
    <>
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
                      onClick={() => handleViewInvoice(app.id)}
                      className="text-primary hover:underline inline-flex items-center gap-1"
                    >
                      <Download size={14} />
                      View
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
                      app.approvedDocument ? (
                        <button
                          onClick={() => handleViewDocument(app.id, app.approvedDocument, "Verification Confirmation")}
                          className="btn-success btn-sm text-xs"
                        >
                          View Document
                        </button>
                      ) : (
                        <span className="text-xs text-green-600 font-medium">Completed</span>
                      )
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
      <div className="mt-4 text-sm text-muted-foreground">
        Showing {applications.length} applications
      </div>
    </>
  );
};

// ─── Profile Tab ─────────────────────────────────────────────

const ProfileRow = ({ label, value }: { label: string; value?: string | number | null }) => (
  <tr>
    <td className="font-medium bg-muted/50 w-1/3 py-3 px-4">{label}</td>
    <td className="py-3 px-4">{value || "-"}</td>
  </tr>
);

const ProfileTab = ({ profile, loading }: { profile: any; loading: boolean }) => {
  if (loading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="bg-white rounded-lg shadow-sm border p-6 animate-pulse">
            <div className="h-5 bg-gray-200 rounded w-40 mb-4" />
            <div className="space-y-3">
              <div className="h-4 bg-gray-200 rounded w-full" />
              <div className="h-4 bg-gray-200 rounded w-3/4" />
              <div className="h-4 bg-gray-200 rounded w-1/2" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="bg-white rounded-lg shadow-sm border p-8 text-center text-gray-400">
        Unable to load profile information.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Organization Details */}
      <div className="bg-white rounded-lg shadow-sm border overflow-hidden">
        <div className="bg-[#8B0000] px-5 py-3">
          <h3 className="text-white font-semibold">Organization Details</h3>
        </div>
        <table className="portal-table">
          <tbody>
            <ProfileRow label="Legal Name" value={profile.legalName} />
            <ProfileRow label="Agency Type" value={profile.agencyType} />
            <ProfileRow label="Year of Establishment" value={profile.yearOfEstablishment} />
            <ProfileRow label="Registration / License No." value={profile.registrationLicenseNumber} />
            <ProfileRow label="Country of Registration" value={profile.countryOfRegistration} />
            <ProfileRow label="Website" value={profile.websiteUrl} />
            <ProfileRow label="Registration Status" value={profile.registrationStatus} />
            <ProfileRow label="Member Since" value={profile.createdAt ? new Date(profile.createdAt).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" }) : null} />
          </tbody>
        </table>
      </div>

      {/* Address Details */}
      <div className="bg-white rounded-lg shadow-sm border overflow-hidden">
        <div className="bg-gray-700 px-5 py-3">
          <h3 className="text-white font-semibold">Address Details</h3>
        </div>
        <table className="portal-table">
          <tbody>
            <ProfileRow label="Registered Address" value={profile.registeredAddress} />
            <ProfileRow label="Operational Address" value={profile.operationalAddress} />
          </tbody>
        </table>
      </div>

      {/* Tax / Compliance */}
      <div className="bg-white rounded-lg shadow-sm border overflow-hidden">
        <div className="bg-gray-700 px-5 py-3">
          <h3 className="text-white font-semibold">Tax &amp; Compliance</h3>
        </div>
        <table className="portal-table">
          <tbody>
            <ProfileRow label="GST Number" value={profile.gstNumber} />
            <ProfileRow label="PAN Number" value={profile.panNumber} />
          </tbody>
        </table>
      </div>

      {/* Contact Person */}
      <div className="bg-white rounded-lg shadow-sm border overflow-hidden">
        <div className="bg-gray-700 px-5 py-3">
          <h3 className="text-white font-semibold">Contact Person</h3>
        </div>
        <table className="portal-table">
          <tbody>
            <ProfileRow label="Name" value={`${profile.contactFirstName || ""} ${profile.contactLastName || ""}`.trim()} />
            <ProfileRow label="Designation" value={profile.contactDesignation} />
            <ProfileRow label="Email" value={profile.contactEmail} />
            <ProfileRow label="Mobile" value={profile.contactMobile} />
            <ProfileRow label="Alternate Phone" value={profile.contactAlternatePhone} />
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default ThirdPartyDashboardPage;
