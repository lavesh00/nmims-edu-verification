import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { adminApi } from "@/api/admin";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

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

  useEffect(() => { fetchVerificationRequests(); }, []);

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

  const handleLogout = () => {
    logout();
    toast({ title: "Logged Out", description: "You have been successfully logged out" });
    navigate("/");
  };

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
      case "PENDING_PAYMENT_APPROVAL": return "Awaiting Payment";
      case "PAYMENT_APPROVED": return "Payment Approved";
      case "PAYMENT_REJECTED": return "Rejected";
      case "IN_PROCESS": return "In Review";
      case "COMPLETED": return "Completed";
      default: return status || "Pending";
    }
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return "-";
    return new Date(dateString).toLocaleDateString("en-IN", { day: "2-digit", month: "2-digit", year: "numeric" });
  };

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
              className={`px-4 py-2 text-sm font-medium rounded ${activeTab === tab ? "bg-blue-500 text-white" : "bg-gray-200 text-gray-700 hover:bg-gray-300"}`}
            >
              {tab === "verifications" ? "Verification Requests" : tab === "agencies" ? "Agency Management" : tab === "admins" ? "Admin Management" : "User Management"}
            </button>
          ))}
          <button onClick={() => navigate("/admin/reports")} className="px-4 py-2 text-sm font-medium rounded bg-gray-200 text-gray-700 hover:bg-gray-300 ml-auto">
            Reports
          </button>
        </div>

        {/* ========== VERIFICATION REQUESTS TAB ========== */}
        {activeTab === "verifications" && (
          <>
            {paymentPendingRequests.length > 0 && (
              <div className="mb-12">
                <div className="bg-orange-50 border-l-4 border-orange-400 p-4 mb-4">
                  <h2 className="text-xl font-bold text-orange-900 mb-1">Payment Approval Queue</h2>
                  <p className="text-sm text-orange-700">{paymentPendingRequests.length} requests pending</p>
                </div>
                <div className="overflow-x-auto border rounded-lg bg-white">
                  <table className="w-full border-collapse">
                    <thead>
                      <tr className="bg-orange-100">
                        <th className="border px-4 py-2 text-left text-sm font-semibold">SR.</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Name</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Student No.</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Amount</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Type</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Date</th>
                        <th className="border px-4 py-2 text-left text-sm font-semibold">Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {paymentPendingRequests.map((req, i) => (
                        <tr key={req.id} className="border-b hover:bg-orange-50">
                          <td className="border px-4 py-3 text-sm">{i + 1}</td>
                          <td className="border px-4 py-3 text-sm">{req.firstName} {req.lastName}</td>
                          <td className="border px-4 py-3 text-sm">{req.studentNumber}</td>
                          <td className="border px-4 py-3 text-sm font-bold text-green-700">Rs. {req.amountPayable}/-</td>
                          <td className="border px-4 py-3 text-sm"><span className="bg-blue-100 text-blue-800 px-2 py-1 rounded text-xs">{req.requestType}</span></td>
                          <td className="border px-4 py-3 text-sm">{formatDate(req.createdAt)}</td>
                          <td className="border px-4 py-3 text-sm space-x-2">
                            <button onClick={() => approvePayment(req.id)} className="bg-green-500 text-white px-3 py-1 rounded text-xs hover:bg-green-600">Approve</button>
                            <button onClick={() => rejectPayment(req.id)} className="bg-red-500 text-white px-3 py-1 rounded text-xs hover:bg-red-600">Reject</button>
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
              <div className="text-center py-12 text-gray-500">Loading...</div>
            ) : (
              <div className="overflow-x-auto border rounded-lg">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="bg-blue-100">
                      <th className="border px-3 py-2 text-left text-xs font-semibold">SR.</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Date</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Name</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">SAP No.</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">School</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Programme</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Year</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Amount</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Status</th>
                      <th className="border px-3 py-2 text-left text-xs font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {verificationRequests.map((req, i) => (
                      <tr key={req.id} className="border-b hover:bg-gray-50">
                        <td className="border px-3 py-2 text-sm">{i + 1}</td>
                        <td className="border px-3 py-2 text-sm">{formatDate(req.createdAt)}</td>
                        <td className="border px-3 py-2 text-sm">{req.firstName} {req.lastName}</td>
                        <td className="border px-3 py-2 text-sm">{req.studentNumber}</td>
                        <td className="border px-3 py-2 text-sm">{req.schoolName || "-"}</td>
                        <td className="border px-3 py-2 text-sm">{req.programmeName || "-"}</td>
                        <td className="border px-3 py-2 text-sm">{req.yearOfPassing || "-"}</td>
                        <td className="border px-3 py-2 text-sm">Rs. {req.amountPayable ?? 0}/-</td>
                        <td className="border px-3 py-2 text-sm">
                          <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusBadge(req.status)}`}>{getStatusDisplay(req.status)}</span>
                        </td>
                        <td className="border px-3 py-2 text-sm">
                          <button onClick={() => navigate(`/admin/verification/${req.id}`)} className="bg-blue-500 text-white px-3 py-1 rounded text-xs hover:bg-blue-600">View/Process</button>
                        </td>
                      </tr>
                    ))}
                    {verificationRequests.length === 0 && (
                      <tr><td colSpan={10} className="border px-4 py-8 text-center text-gray-500">No verification requests found</td></tr>
                    )}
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
              <div className="text-center py-12 text-gray-500">Loading agencies...</div>
            ) : (
              <div className="overflow-x-auto border rounded-lg">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="bg-blue-100">
                      <th className="border px-4 py-2 text-left text-sm font-semibold">SR.</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Legal Name</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Type</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Contact</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Email</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Status</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {agencies.map((a, i) => {
                      const status = a.registrationStatus || a.status || "Pending";
                      const isPending = status === "Pending";
                      const isApproved = status === "Approved";
                      const isRejected = status === "Rejected";
                      return (
                        <tr key={a.id} className="border-b hover:bg-gray-50">
                          <td className="border px-4 py-3 text-sm">{i + 1}</td>
                          <td className="border px-4 py-3 text-sm font-medium">{a.legalName || a.legal_name}</td>
                          <td className="border px-4 py-3 text-sm">{a.agencyType || a.agency_type || "-"}</td>
                          <td className="border px-4 py-3 text-sm">{a.contactFirstName || a.contact_first_name} {a.contactLastName || a.contact_last_name}</td>
                          <td className="border px-4 py-3 text-sm">{a.contactEmail || a.contact_email}</td>
                          <td className="border px-4 py-3 text-sm">
                            <span className={`px-2 py-1 rounded text-xs font-medium ${isApproved ? "bg-green-100 text-green-800" : isRejected ? "bg-red-100 text-red-800" : "bg-yellow-100 text-yellow-800"}`}>
                              {status}
                            </span>
                          </td>
                          <td className="border px-4 py-3 text-sm space-x-1">
                            {isPending && (
                              <>
                                <button onClick={() => handleApproveAgency(a.id)} className="bg-green-500 text-white px-2 py-1 rounded text-xs hover:bg-green-600">Approve</button>
                                <AlertDialog>
                                  <AlertDialogTrigger asChild>
                                    <button className="bg-red-500 text-white px-2 py-1 rounded text-xs hover:bg-red-600">Reject</button>
                                  </AlertDialogTrigger>
                                  <AlertDialogContent>
                                    <AlertDialogHeader>
                                      <AlertDialogTitle>Reject Agency?</AlertDialogTitle>
                                      <AlertDialogDescription>Provide a reason for rejection.</AlertDialogDescription>
                                    </AlertDialogHeader>
                                    <textarea value={rejectRemarks} onChange={(e) => setRejectRemarks(e.target.value)} placeholder="Rejection remarks..." className="w-full border rounded px-3 py-2 text-sm mb-3" rows={3} />
                                    <div className="flex gap-3">
                                      <AlertDialogCancel onClick={() => setRejectRemarks("")}>Cancel</AlertDialogCancel>
                                      <AlertDialogAction onClick={() => handleRejectAgency(a.id)} className="bg-red-500 hover:bg-red-600 text-white">Reject</AlertDialogAction>
                                    </div>
                                  </AlertDialogContent>
                                </AlertDialog>
                              </>
                            )}
                            <AlertDialog>
                              <AlertDialogTrigger asChild>
                                <button className="bg-gray-500 text-white px-2 py-1 rounded text-xs hover:bg-gray-600">Delete</button>
                              </AlertDialogTrigger>
                              <AlertDialogContent>
                                <AlertDialogHeader>
                                  <AlertDialogTitle>Delete Agency?</AlertDialogTitle>
                                  <AlertDialogDescription>This will permanently delete the agency and all their verification requests.</AlertDialogDescription>
                                </AlertDialogHeader>
                                <div className="flex gap-3">
                                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                                  <AlertDialogAction onClick={() => handleDeleteAgency(a.id)} className="bg-red-500 hover:bg-red-600 text-white">Delete</AlertDialogAction>
                                </div>
                              </AlertDialogContent>
                            </AlertDialog>
                          </td>
                        </tr>
                      );
                    })}
                    {agencies.length === 0 && (
                      <tr><td colSpan={7} className="border px-4 py-8 text-center text-gray-500">No agencies found</td></tr>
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
                <button onClick={() => setShowCreateAdmin(!showCreateAdmin)} className="bg-blue-500 text-white px-4 py-2 rounded text-sm hover:bg-blue-600">
                  {showCreateAdmin ? "Cancel" : "Create New Admin"}
                </button>
              )}
            </div>

            {/* Create Admin Form */}
            {showCreateAdmin && (
              <div className="border rounded-lg p-6 mb-6 bg-gray-50">
                <h3 className="font-semibold mb-4">Create New Admin</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm mb-1">Username *</label>
                    <input type="text" value={newAdmin.username} onChange={(e) => setNewAdmin({ ...newAdmin, username: e.target.value })} className="w-full border rounded px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="block text-sm mb-1">Password *</label>
                    <input type="password" value={newAdmin.password} onChange={(e) => setNewAdmin({ ...newAdmin, password: e.target.value })} className="w-full border rounded px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="block text-sm mb-1">Full Name *</label>
                    <input type="text" value={newAdmin.full_name} onChange={(e) => setNewAdmin({ ...newAdmin, full_name: e.target.value })} className="w-full border rounded px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="block text-sm mb-1">Email</label>
                    <input type="email" value={newAdmin.email} onChange={(e) => setNewAdmin({ ...newAdmin, email: e.target.value })} className="w-full border rounded px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="block text-sm mb-1">Role</label>
                    <select value={newAdmin.role} onChange={(e) => setNewAdmin({ ...newAdmin, role: e.target.value })} className="w-full border rounded px-3 py-2 text-sm">
                      <option value="admin">Admin</option>
                      <option value="super_admin">Super Admin</option>
                    </select>
                  </div>
                </div>
                <button onClick={handleCreateAdmin} className="mt-4 bg-green-500 text-white px-6 py-2 rounded text-sm hover:bg-green-600">Create Admin</button>
              </div>
            )}

            {adminsLoading ? (
              <div className="text-center py-12 text-gray-500">Loading admins...</div>
            ) : (
              <div className="overflow-x-auto border rounded-lg">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="bg-blue-100">
                      <th className="border px-4 py-2 text-left text-sm font-semibold">SR.</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Username</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Full Name</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Email</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Role</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Created</th>
                      {isSuperAdmin && <th className="border px-4 py-2 text-left text-sm font-semibold">Action</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {admins.map((a, i) => (
                      <tr key={a.id} className="border-b hover:bg-gray-50">
                        <td className="border px-4 py-3 text-sm">{i + 1}</td>
                        <td className="border px-4 py-3 text-sm font-medium">{a.username}</td>
                        <td className="border px-4 py-3 text-sm">{a.fullName}</td>
                        <td className="border px-4 py-3 text-sm">{a.email || "-"}</td>
                        <td className="border px-4 py-3 text-sm">
                          <span className={`px-2 py-1 rounded text-xs font-medium ${a.role === "super_admin" ? "bg-purple-100 text-purple-800" : "bg-blue-100 text-blue-800"}`}>
                            {a.role === "super_admin" ? "Super Admin" : "Admin"}
                          </span>
                        </td>
                        <td className="border px-4 py-3 text-sm">{formatDate(a.createdAt)}</td>
                        {isSuperAdmin && (
                          <td className="border px-4 py-3 text-sm">
                            {a.id !== user?.id && (
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <button className="bg-red-500 text-white px-2 py-1 rounded text-xs hover:bg-red-600">Delete</button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Admin?</AlertDialogTitle>
                                    <AlertDialogDescription>This will permanently delete admin '{a.username}'.</AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <div className="flex gap-3">
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => handleDeleteAdmin(a.id)} className="bg-red-500 hover:bg-red-600 text-white">Delete</AlertDialogAction>
                                  </div>
                                </AlertDialogContent>
                              </AlertDialog>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                    {admins.length === 0 && (
                      <tr><td colSpan={isSuperAdmin ? 7 : 6} className="border px-4 py-8 text-center text-gray-500">No admin users found</td></tr>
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
              <div className="text-center py-12 text-gray-500">Loading users...</div>
            ) : (
              <div className="overflow-x-auto border rounded-lg">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="bg-blue-100">
                      <th className="border px-4 py-2 text-left text-sm font-semibold">SR.</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Name</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Email</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Phone</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Type</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Created</th>
                      <th className="border px-4 py-2 text-left text-sm font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u, i) => (
                      <tr key={u.id} className="border-b hover:bg-gray-50">
                        <td className="border px-4 py-3 text-sm">{i + 1}</td>
                        <td className="border px-4 py-3 text-sm font-medium">{u.firstName} {u.lastName}</td>
                        <td className="border px-4 py-3 text-sm">{u.email}</td>
                        <td className="border px-4 py-3 text-sm">{u.phone || "-"}</td>
                        <td className="border px-4 py-3 text-sm">{u.userType}</td>
                        <td className="border px-4 py-3 text-sm">{formatDate(u.createdAt)}</td>
                        <td className="border px-4 py-3 text-sm">
                          <AlertDialog>
                            <AlertDialogTrigger asChild>
                              <button className="bg-red-500 text-white px-2 py-1 rounded text-xs hover:bg-red-600">Delete</button>
                            </AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete User?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete user '{u.firstName} {u.lastName}' and all their data.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleDeleteUser(u.id)} className="bg-red-500 hover:bg-red-600 text-white">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {users.length === 0 && (
                      <tr><td colSpan={7} className="border px-4 py-8 text-center text-gray-500">No users found</td></tr>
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
