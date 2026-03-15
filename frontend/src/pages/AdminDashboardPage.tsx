import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { adminApi } from "@/api/admin";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";
import { TableSkeleton } from "@/components/LoadingSkeleton";
import EmptyState from "@/components/EmptyState";
import { formatDate as sharedFormatDate } from "@/lib/statusUtils";
import { KPICardsGrid } from "@/components/admin/KPICards";
import {
  DailyTrendChart,
  StatusDistributionChart,
  PendingVsCompletedChart,
} from "@/components/admin/AnalyticsCharts";
import DaysSelector from "@/components/admin/DaysSelector";
import PendingByDaysWidget from "@/components/admin/PendingByDaysWidget";

type TabType = "verifications" | "agencies" | "admins" | "users";

const AdminDashboardPage = () => {
  const navigate = useNavigate();
  const { logout, user } = useAuth();
  const [verificationRequests, setVerificationRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<TabType>("verifications");

  // Agency management
  const [agencies, setAgencies] = useState<any[]>([]);
  const [agenciesLoading, setAgenciesLoading] = useState(false);
  const [rejectRemarks, setRejectRemarks] = useState("");

  // Admin management
  const [admins, setAdmins] = useState<any[]>([]);
  const [adminsLoading, setAdminsLoading] = useState(false);
  const [showCreateAdmin, setShowCreateAdmin] = useState(false);
  const [newAdmin, setNewAdmin] = useState({ username: "", password: "", full_name: "", email: "", role: "admin" });

  // User management
  const [users, setUsers] = useState<any[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);

  // Analytics
  const [analytics, setAnalytics] = useState<any>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [pendingByDays, setPendingByDays] = useState<any>(null);
  const [selectedDays, setSelectedDays] = useState(30);

  useEffect(() => { 
    fetchVerificationRequests();
    fetchAnalyticsData(30);
  }, []);

  useEffect(() => {
    if (activeTab === "agencies") fetchAgencies();
    if (activeTab === "admins") fetchAdmins();
    if (activeTab === "users") fetchUsers();
  }, [activeTab]);

  const fetchVerificationRequests = async () => {
    setLoading(true);
    try {
      const res = await adminApi.getVerificationRequests();
      setVerificationRequests(res.requests || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load", variant: "destructive" });
    } finally { setLoading(false); }
  };

  const fetchAgencies = async () => {
    setAgenciesLoading(true);
    try {
      const res = await adminApi.getAgencies();
      setAgencies(res.agencies || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load agencies", variant: "destructive" });
    } finally { setAgenciesLoading(false); }
  };

  const fetchAdmins = async () => {
    setAdminsLoading(true);
    try {
      const res = await adminApi.getAdmins();
      setAdmins(res.admins || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load admins", variant: "destructive" });
    } finally { setAdminsLoading(false); }
  };

  const fetchUsers = async () => {
    setUsersLoading(true);
    try {
      const res = await adminApi.getUsers();
      setUsers(res.users || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load users", variant: "destructive" });
    } finally { setUsersLoading(false); }
  };

  const fetchAnalyticsData = async (days: number) => {
    setAnalyticsLoading(true);
    try {
      const res = await adminApi.getDashboardAnalytics({ days });
      setAnalytics(res);
      
      // Fetch pending by days
      const pendingRes = await adminApi.getPendingByDays({ days });
      setPendingByDays(pendingRes);
    } catch (err: any) {
      console.error("Failed to load analytics:", err);
    } finally { setAnalyticsLoading(false); }
  };

  const handleDaysChange = (days: number) => {
    setSelectedDays(days);
    fetchAnalyticsData(days);
  };

  const handleLogout = () => {
    logout();
    toast({ title: "Logged Out", description: "You have been successfully logged out" });
    navigate("/");
  };

  const formatDate = sharedFormatDate;

  // Verification request actions
  const approvePayment = async (id: string) => {
    try {
      await adminApi.approvePayment(id);
      toast({ title: "Payment Approved" });
      fetchVerificationRequests();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const rejectPayment = async (id: string) => {
    try {
      await adminApi.rejectPayment(id);
      toast({ title: "Payment Rejected", variant: "destructive" });
      fetchVerificationRequests();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  // Agency actions
  const handleApproveAgency = async (id: string) => {
    try {
      await adminApi.approveAgency(id);
      toast({ title: "Agency Approved", description: "Agency can now login." });
      fetchAgencies();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const handleRejectAgency = async (id: string) => {
    if (!rejectRemarks.trim()) {
      toast({ title: "Error", description: "Please provide remarks", variant: "destructive" });
      return;
    }
    try {
      await adminApi.rejectAgency(id, rejectRemarks);
      setRejectRemarks("");
      toast({ title: "Agency Rejected", variant: "destructive" });
      fetchAgencies();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const handleDeleteAgency = async (id: string) => {
    try {
      await adminApi.deleteAgency(id);
      toast({ title: "Agency Deleted" });
      fetchAgencies();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  // Admin actions
  const handleCreateAdmin = async () => {
    if (!newAdmin.username || !newAdmin.password || !newAdmin.full_name) {
      toast({ title: "Error", description: "Username, password, and full name are required", variant: "destructive" });
      return;
    }
    try {
      await adminApi.createAdmin(newAdmin);
      toast({ title: "Admin Created", description: `Admin '${newAdmin.username}' created successfully.` });
      setNewAdmin({ username: "", password: "", full_name: "", email: "", role: "admin" });
      setShowCreateAdmin(false);
      fetchAdmins();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const handleDeleteAdmin = async (id: string) => {
    try {
      await adminApi.deleteAdmin(id);
      toast({ title: "Admin Deleted" });
      fetchAdmins();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  // User actions
  const handleDeleteUser = async (id: string) => {
    try {
      await adminApi.deleteUser(id);
      toast({ title: "User Deleted" });
      fetchUsers();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const paymentPendingRequests = verificationRequests.filter((r) => r.status === "PENDING_PAYMENT_APPROVAL");
  const isSuperAdmin = user?.role === "super_admin";

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader showLogout userType="University Admin" onLogout={handleLogout} />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        {/* Tab Navigation */}
        <div className="flex gap-2 mb-6 flex-wrap">
          {(["verifications", "agencies", "admins", "users"] as TabType[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 text-sm font-medium rounded-sm ${activeTab === tab ? "btn-primary" : "btn-secondary"}`}
            >
              {tab === "verifications" ? "Verification Requests" : tab === "agencies" ? "Agency Management" : tab === "admins" ? "Admin Management" : "User Management"}
            </button>
          ))}
          <button onClick={() => navigate("/admin/reports")} className="btn-secondary ml-auto">
            Reports
          </button>
        </div>

        {/* ========== ANALYTICS SECTION (VERIFICATIONS TAB ONLY) ========== */}
        {activeTab === "verifications" && (
          <div className="mb-12">
            <div className="flex items-center justify-between mb-6 flex-wrap gap-4">
              <h2 className="text-2xl font-bold">Quick Overview</h2>
              <DaysSelector 
                selectedDays={selectedDays}
                onDaysChange={handleDaysChange}
                loading={analyticsLoading}
              />
            </div>
            
            {/* KPI Cards */}
            <KPICardsGrid 
              total={analytics?.total_requests}
              pending={analytics?.pending_payments}
              revenue={analytics?.revenue_collected}
              loading={analyticsLoading} 
            />

            {/* Pending By Days Widget */}
            {pendingByDays && (
              <div className="mb-8">
                <PendingByDaysWidget data={pendingByDays} />
              </div>
            )}

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
              <DailyTrendChart data={analytics?.daily_submissions} loading={analyticsLoading} />
              <StatusDistributionChart data={analytics?.status_distribution} loading={analyticsLoading} />
            </div>

            {/* Pending vs Completed Chart */}
            <div className="mb-8">
              <PendingVsCompletedChart 
                pending={analytics?.pending_payments}
                completed={analytics?.completed_count}
                rejected={analytics?.rejected_count}
                loading={analyticsLoading}
              />
            </div>

            <hr className="my-8" />
          </div>
        )}

        {/* ========== VERIFICATION REQUESTS TAB ========== */}
        {activeTab === "verifications" && (
          <>
            {paymentPendingRequests.length > 0 && (
              <div className="mb-12">
                <div className="note-box mb-4">
                  <h2 className="text-xl font-bold mb-1">Payment Approval Queue</h2>
                  <p className="text-sm text-muted-foreground">{paymentPendingRequests.length} requests pending</p>
                </div>
                <div className="table-wrapper">
                  <table className="portal-table">
                    <thead>
                      <tr>
                        <th>SR.</th>
                        <th>Name</th>
                        <th>Student No.</th>
                        <th>Amount</th>
                        <th>Type</th>
                        <th>Date</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {paymentPendingRequests.map((req, i) => (
                        <tr key={req.id}>
                          <td>{i + 1}</td>
                          <td>{req.firstName} {req.lastName}</td>
                          <td>{req.studentNumber}</td>
                          <td className="font-bold text-success">Rs. {req.amountPayable}/-</td>
                          <td><span className="status-inprocess">{req.requestType}</span></td>
                          <td>{formatDate(req.createdAt)}</td>
                          <td className="space-x-2">
                            <button onClick={() => approvePayment(req.id)} className="btn-success btn-sm">Approve</button>
                            <button onClick={() => rejectPayment(req.id)} className="btn-destructive btn-sm">Reject</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <h1 className="text-2xl font-bold mb-8">All Verification Requests</h1>
            {loading ? (
              <TableSkeleton rows={5} cols={10} />
            ) : verificationRequests.length === 0 ? (
              <EmptyState title="No verification requests found" description="Requests will appear here once students apply." />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      <th>Date</th>
                      <th>Name</th>
                      <th>SAP No.</th>
                      <th>School</th>
                      <th>Programme</th>
                      <th>Year</th>
                      <th>Amount</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {verificationRequests.map((req, i) => (
                      <tr key={req.id}>
                        <td>{i + 1}</td>
                        <td>{formatDate(req.createdAt)}</td>
                        <td className="font-medium">{req.firstName} {req.lastName}</td>
                        <td>{req.studentNumber}</td>
                        <td>{req.schoolName || "-"}</td>
                        <td>{req.programmeName || "-"}</td>
                        <td>{req.yearOfPassing || "-"}</td>
                        <td>Rs. {req.amountPayable ?? 0}/-</td>
                        <td><StatusBadge status={req.status} /></td>
                        <td>
                          <button onClick={() => navigate(`/admin/verification/${req.id}`)} className="btn-primary btn-sm">View/Process</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {/* ========== AGENCY MANAGEMENT TAB ========== */}
        {activeTab === "agencies" && (
          <>
            <h1 className="text-2xl font-bold mb-8">Agency Management</h1>
            {agenciesLoading ? (
              <TableSkeleton rows={5} cols={7} />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      <th>Legal Name</th>
                      <th>Type</th>
                      <th>Contact</th>
                      <th>Email</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {agencies.map((a, i) => {
                      const status = a.registrationStatus || a.status || "Pending";
                      const isPending = status === "Pending";
                      const isApproved = status === "Approved";
                      const isRejected = status === "Rejected";
                      return (
                        <tr key={a.id}>
                          <td>{i + 1}</td>
                          <td className="font-medium">{a.legalName || a.legal_name}</td>
                          <td>{a.agencyType || a.agency_type || "-"}</td>
                          <td>{a.contactFirstName || a.contact_first_name} {a.contactLastName || a.contact_last_name}</td>
                          <td>{a.contactEmail || a.contact_email}</td>
                          <td>
                            <span className={isApproved ? "status-completed" : isRejected ? "status-rejected" : "status-pending"}>
                              {status}
                            </span>
                          </td>
                          <td className="space-x-1">
                            {isPending && (
                              <>
                                <button onClick={() => handleApproveAgency(a.id)} className="btn-success btn-sm">Approve</button>
                                <AlertDialog>
                                  <AlertDialogTrigger asChild>
                                    <button className="btn-destructive btn-sm">Reject</button>
                                  </AlertDialogTrigger>
                                  <AlertDialogContent>
                                    <AlertDialogHeader>
                                      <AlertDialogTitle>Reject Agency?</AlertDialogTitle>
                                      <AlertDialogDescription>Provide a reason for rejection.</AlertDialogDescription>
                                    </AlertDialogHeader>
                                    <textarea value={rejectRemarks} onChange={(e) => setRejectRemarks(e.target.value)} placeholder="Rejection remarks..." className="form-textarea mb-3" rows={3} />
                                    <div className="flex gap-3">
                                      <AlertDialogCancel onClick={() => setRejectRemarks("")}>Cancel</AlertDialogCancel>
                                      <AlertDialogAction onClick={() => handleRejectAgency(a.id)} className="btn-destructive">Reject</AlertDialogAction>
                                    </div>
                                  </AlertDialogContent>
                                </AlertDialog>
                              </>
                            )}
                            <AlertDialog>
                              <AlertDialogTrigger asChild>
                                <button className="btn-secondary btn-sm">Delete</button>
                              </AlertDialogTrigger>
                              <AlertDialogContent>
                                <AlertDialogHeader>
                                  <AlertDialogTitle>Delete Agency?</AlertDialogTitle>
                                  <AlertDialogDescription>This will permanently delete the agency and all their verification requests.</AlertDialogDescription>
                                </AlertDialogHeader>
                                <div className="flex gap-3">
                                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                                  <AlertDialogAction onClick={() => handleDeleteAgency(a.id)} className="btn-destructive">Delete</AlertDialogAction>
                                </div>
                              </AlertDialogContent>
                            </AlertDialog>
                          </td>
                        </tr>
                      );
                    })}
                    {agencies.length === 0 && (
                      <tr><td colSpan={7} className="text-center py-8 text-muted-foreground">No agencies found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {/* ========== ADMIN MANAGEMENT TAB ========== */}
        {activeTab === "admins" && (
          <>
            <div className="flex items-center justify-between mb-8">
              <h1 className="text-2xl font-bold">Admin Management</h1>
              {isSuperAdmin && (
                <button onClick={() => setShowCreateAdmin(!showCreateAdmin)} className="btn-primary">
                  {showCreateAdmin ? "Cancel" : "Create New Admin"}
                </button>
              )}
            </div>

            {/* Create Admin Form */}
            {showCreateAdmin && (
              <div className="form-section">
                <h3 className="font-semibold mb-4">Create New Admin</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="form-label">Username *</label>
                    <input type="text" value={newAdmin.username} onChange={(e) => setNewAdmin({ ...newAdmin, username: e.target.value })} className="form-input" />
                  </div>
                  <div>
                    <label className="form-label">Password *</label>
                    <input type="password" value={newAdmin.password} onChange={(e) => setNewAdmin({ ...newAdmin, password: e.target.value })} className="form-input" />
                  </div>
                  <div>
                    <label className="form-label">Full Name *</label>
                    <input type="text" value={newAdmin.full_name} onChange={(e) => setNewAdmin({ ...newAdmin, full_name: e.target.value })} className="form-input" />
                  </div>
                  <div>
                    <label className="form-label">Email</label>
                    <input type="email" value={newAdmin.email} onChange={(e) => setNewAdmin({ ...newAdmin, email: e.target.value })} className="form-input" />
                  </div>
                  <div>
                    <label className="form-label">Role</label>
                    <select value={newAdmin.role} onChange={(e) => setNewAdmin({ ...newAdmin, role: e.target.value })} className="form-select">
                      <option value="admin">Admin</option>
                      <option value="super_admin">Super Admin</option>
                    </select>
                  </div>
                </div>
                <button onClick={handleCreateAdmin} className="mt-4 btn-success">Create Admin</button>
              </div>
            )}

            {adminsLoading ? (
              <TableSkeleton rows={5} cols={7} />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      <th>Username</th>
                      <th>Full Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Created</th>
                      {isSuperAdmin && <th>Action</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {admins.map((a, i) => (
                      <tr key={a.id}>
                        <td>{i + 1}</td>
                        <td className="font-medium">{a.username}</td>
                        <td>{a.fullName}</td>
                        <td>{a.email || "-"}</td>
                        <td>
                          <span className={a.role === "super_admin" ? "status-inprocess" : "status-completed"}>
                            {a.role === "super_admin" ? "Super Admin" : "Admin"}
                          </span>
                        </td>
                        <td>{formatDate(a.createdAt)}</td>
                        {isSuperAdmin && (
                          <td>
                            {a.id !== user?.id && (
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <button className="btn-destructive btn-sm">Delete</button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Admin?</AlertDialogTitle>
                                    <AlertDialogDescription>This will permanently delete admin '{a.username}'.</AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <div className="flex gap-3">
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => handleDeleteAdmin(a.id)} className="btn-destructive">Delete</AlertDialogAction>
                                  </div>
                                </AlertDialogContent>
                              </AlertDialog>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                    {admins.length === 0 && (
                      <tr><td colSpan={isSuperAdmin ? 7 : 6} className="text-center py-8 text-muted-foreground">No admin users found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {/* ========== USER MANAGEMENT TAB ========== */}
        {activeTab === "users" && (
          <>
            <h1 className="text-2xl font-bold mb-8">User Management</h1>
            {usersLoading ? (
              <TableSkeleton rows={5} cols={7} />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Phone</th>
                      <th>Type</th>
                      <th>Created</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u, i) => (
                      <tr key={u.id}>
                        <td>{i + 1}</td>
                        <td className="font-medium">{u.firstName} {u.lastName}</td>
                        <td>{u.email}</td>
                        <td>{u.phone || "-"}</td>
                        <td>{u.userType}</td>
                        <td>{formatDate(u.createdAt)}</td>
                        <td>
                          <AlertDialog>
                            <AlertDialogTrigger asChild>
                              <button className="btn-destructive btn-sm">Delete</button>
                            </AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete User?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete user '{u.firstName} {u.lastName}' and all their data.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleDeleteUser(u.id)} className="btn-destructive">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {users.length === 0 && (
                      <tr><td colSpan={7} className="text-center py-8 text-muted-foreground">No users found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </main>
      <PortalFooter />
    </div>
  );
};

export default AdminDashboardPage;
