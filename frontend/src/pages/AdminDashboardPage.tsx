import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { adminApi } from "@/api/admin";
import { masterApi } from "@/api/master";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";
import StatusBadge from "@/components/StatusBadge";
import { TableSkeleton } from "@/components/LoadingSkeleton";
import EmptyState from "@/components/EmptyState";
import { useDocumentViewer } from "@/hooks/useDocumentViewer";
import { formatDate as sharedFormatDate } from "@/lib/statusUtils";
import DashboardAnalytics from "@/components/admin/DashboardAnalytics";

type TabType = "dashboard" | "verifications" | "agencies" | "admins" | "forwarded" | "masterData";

const AdminDashboardPage = () => {
  const navigate = useNavigate();
  const { logout, user } = useAuth();
  const [verificationRequests, setVerificationRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<TabType>("dashboard");
  const { viewDocument, viewerElement } = useDocumentViewer();

  // Dashboard filters
  const [filters, setFilters] = useState({ from_date: "", to_date: "", school_id: "", sap_no: "", name: "", status: "" });
  const [filterSchools, setFilterSchools] = useState<any[]>([]);

  // Agency management
  const [agencies, setAgencies] = useState<any[]>([]);
  const [agenciesLoading, setAgenciesLoading] = useState(false);
  const [rejectRemarks, setRejectRemarks] = useState("");
  const [selectedAgency, setSelectedAgency] = useState<any>(null);
  const [agencyDetailLoading, setAgencyDetailLoading] = useState(false);
  const [agencyEditData, setAgencyEditData] = useState<any>({});
  const [agencySaving, setAgencySaving] = useState(false);
  const [agencyEditMode, setAgencyEditMode] = useState(false);

  // Admin management
  const [admins, setAdmins] = useState<any[]>([]);
  const [adminsLoading, setAdminsLoading] = useState(false);
  const [showCreateAdmin, setShowCreateAdmin] = useState(false);
  const [newAdmin, setNewAdmin] = useState({ username: "", password: "", full_name: "", email: "", role: "admin" });

  // Forwarded requests
  const [forwardedRequests, setForwardedRequests] = useState<any[]>([]);
  const [forwardedLoading, setForwardedLoading] = useState(false);

  // Master data management
  const [masterSchools, setMasterSchools] = useState<any[]>([]);
  const [masterCampuses, setMasterCampuses] = useState<any[]>([]);
  const [masterProgrammes, setMasterProgrammes] = useState<any[]>([]);
  const [masterFeeRules, setMasterFeeRules] = useState<any[]>([]);
  const [masterLoading, setMasterLoading] = useState(false);
  const [masterSubTab, setMasterSubTab] = useState<"schools" | "campuses" | "programmes" | "feeRules">("schools");
  const [showMasterForm, setShowMasterForm] = useState(false);
  const [masterFormData, setMasterFormData] = useState<any>({});
  const [editingMasterId, setEditingMasterId] = useState<number | null>(null);

  useEffect(() => {
    if (activeTab === "verifications") { fetchVerificationRequests(); fetchFilterSchools(); }
  }, []);

  useEffect(() => {
    if (activeTab === "verifications") { fetchVerificationRequests(); fetchFilterSchools(); }
    if (activeTab === "agencies") fetchAgencies();
    if (activeTab === "admins") fetchAdmins();
    if (activeTab === "forwarded") fetchForwardedRequests();
    if (activeTab === "masterData") fetchMasterData();
  }, [activeTab, masterSubTab]);

  const fetchFilterSchools = async () => {
    try {
      const res = await masterApi.getSchools();
      setFilterSchools(res.schools || []);
    } catch { /* ignore */ }
  };

  const fetchVerificationRequests = async (filterParams?: any) => {
    setLoading(true);
    try {
      const params = filterParams || {};
      const cleanParams: any = {};
      if (params.from_date) cleanParams.from_date = params.from_date;
      if (params.to_date) cleanParams.to_date = params.to_date;
      if (params.school_id) cleanParams.school_id = Number(params.school_id);
      if (params.sap_no) cleanParams.sap_no = params.sap_no;
      if (params.name) cleanParams.name = params.name;
      if (params.status) cleanParams.status = params.status;
      const res = await adminApi.getVerificationRequests(Object.keys(cleanParams).length > 0 ? cleanParams : undefined);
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

  const fetchForwardedRequests = async () => {
    setForwardedLoading(true);
    try {
      const res = await adminApi.getForwardedRequests();
      setForwardedRequests(res.requests || []);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load forwarded requests", variant: "destructive" });
    } finally { setForwardedLoading(false); }
  };

  const fetchMasterData = async () => {
    setMasterLoading(true);
    try {
      if (masterSubTab === "schools") {
        const res = await masterApi.getSchools();
        setMasterSchools(res.schools || []);
      } else if (masterSubTab === "campuses") {
        const res = await masterApi.getCampuses();
        setMasterCampuses(res.campuses || []);
      } else if (masterSubTab === "programmes") {
        const res = await masterApi.getProgrammes();
        setMasterProgrammes(res.programmes || []);
        // Also fetch campuses for the programme create/edit form
        const campusRes = await masterApi.getCampuses();
        setMasterCampuses(campusRes.campuses || []);
      } else if (masterSubTab === "feeRules") {
        const res = await adminApi.getFeeRulesAdmin();
        setMasterFeeRules(res.fee_rules || res.feeRules || res.rules || []);
      }
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load master data", variant: "destructive" });
    } finally { setMasterLoading(false); }
  };

  const handleLogout = () => {
    logout();
    toast({ title: "Logged Out", description: "You have been successfully logged out" });
    navigate("/");
  };

  const handleSetFeeExemption = async (agencyId: string, grant: boolean) => {
    const reason = grant
      ? window.prompt(
          "Why is this agency exempt from verification fees? " +
          "This is recorded against your account.",
        )
      : window.prompt("Why is the exemption being revoked?") ?? "";
    if (grant && !reason?.trim()) {
      toast({ title: "Reason required", description: "A fee exemption must be justified.", variant: "destructive" });
      return;
    }
    try {
      await adminApi.setAgencyFeeExemption(agencyId, grant, reason || "");
      toast({
        title: grant ? "Exemption granted" : "Exemption revoked",
        description: grant
          ? "This agency's verification requests are now free of charge."
          : "Standard fees now apply to this agency.",
      });
      const detail = await adminApi.getAgencyDetail(agencyId);
      setSelectedAgency(detail);
      fetchAgencies();
    } catch (err: any) {
      toast({ title: "Could not update", description: err.message, variant: "destructive" });
    }
  };

  const handleViewIdProof = (agencyId: string, idProofId: string, filename: string) => {
    viewDocument({
      title: "Agency ID Proof",
      filename: filename || "id-proof",
      load: () => adminApi.fetchAgencyIdProof(agencyId, idProofId),
    });
  };

  const formatDate = sharedFormatDate;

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

  const handleViewAgencyDetail = async (id: string) => {
    setAgencyDetailLoading(true);
    setAgencyEditMode(false);
    try {
      const res = await adminApi.getAgencyDetail(id);
      const agency = res.agency || res;
      setSelectedAgency(agency);
      setAgencyEditData({ ...agency });
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load agency details", variant: "destructive" });
    } finally { setAgencyDetailLoading(false); }
  };

  const handleSaveAgency = async () => {
    if (!selectedAgency) return;
    setAgencySaving(true);
    try {
      await adminApi.updateAgency(selectedAgency.id, agencyEditData);
      toast({ title: "Agency Updated" });
      setSelectedAgency(null);
      fetchAgencies();
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to update agency", variant: "destructive" });
    } finally { setAgencySaving(false); }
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

  // Master data CRUD
  const handleMasterCreate = async () => {
    try {
      if (masterSubTab === "schools") {
        await adminApi.createSchool(masterFormData);
      } else if (masterSubTab === "campuses") {
        await adminApi.createCampus(masterFormData);
      } else if (masterSubTab === "programmes") {
        await adminApi.createProgramme(masterFormData);
      } else if (masterSubTab === "feeRules") {
        await adminApi.createFeeRule(masterFormData);
      }
      toast({ title: "Created Successfully" });
      setShowMasterForm(false);
      setMasterFormData({});
      fetchMasterData();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const handleMasterUpdate = async () => {
    if (editingMasterId === null) return;
    try {
      if (masterSubTab === "schools") {
        await adminApi.updateSchool(editingMasterId, masterFormData);
      } else if (masterSubTab === "campuses") {
        await adminApi.updateCampus(editingMasterId, masterFormData);
      } else if (masterSubTab === "programmes") {
        await adminApi.updateProgramme(editingMasterId, masterFormData);
      } else if (masterSubTab === "feeRules") {
        await adminApi.updateFeeRule(editingMasterId, masterFormData);
      }
      toast({ title: "Updated Successfully" });
      setEditingMasterId(null);
      setShowMasterForm(false);
      setMasterFormData({});
      fetchMasterData();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const handleMasterDelete = async (id: number) => {
    try {
      if (masterSubTab === "schools") {
        await adminApi.deleteSchool(id);
      } else if (masterSubTab === "campuses") {
        await adminApi.deleteCampus(id);
      } else if (masterSubTab === "programmes") {
        await adminApi.deleteProgramme(id);
      } else if (masterSubTab === "feeRules") {
        await adminApi.deleteFeeRule(id);
      }
      toast({ title: "Deleted Successfully" });
      fetchMasterData();
    } catch (err: any) { toast({ title: "Error", description: err.message, variant: "destructive" }); }
  };

  const startMasterEdit = (item: any) => {
    setEditingMasterId(item.id);
    setMasterFormData({ ...item });
    setShowMasterForm(true);
  };

  const startMasterCreate = () => {
    setEditingMasterId(null);
    setMasterFormData({});
    setShowMasterForm(true);
  };

  const handleApplyFilters = () => {
    fetchVerificationRequests(filters);
  };

  const isSuperAdmin = user?.role === "super_admin";

  const tabs: { key: TabType; label: string; superOnly?: boolean }[] = [
    { key: "dashboard", label: "Dashboard" },
    { key: "verifications", label: "Verification Requests" },
    { key: "forwarded", label: "Forwarded Requests" },
    { key: "agencies", label: "Agency Management" },
    { key: "admins", label: "Admin Management" },
    { key: "masterData", label: "Master Data", superOnly: true },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader showLogout userType="University Admin" onLogout={handleLogout} />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        {/* Tab Navigation */}
        <div className="flex gap-2 mb-6 flex-wrap">
          {tabs.filter(t => !t.superOnly || isSuperAdmin).map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`px-4 py-2 text-sm font-medium rounded-sm ${activeTab === tab.key ? "btn-primary" : "btn-secondary"}`}
            >
              {tab.label}
            </button>
          ))}
          <button onClick={() => navigate("/admin/reports")} className="btn-secondary ml-auto">
            Reports
          </button>
        </div>

        {/* ========== DASHBOARD TAB ========== */}
        {activeTab === "dashboard" && (
          <DashboardAnalytics />
        )}

        {/* ========== VERIFICATION REQUESTS TAB ========== */}
        {activeTab === "verifications" && (
          <>
            {/* Filters */}
            <div className="form-section mb-6">
              <h3 className="font-semibold mb-4">Filters</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-4">
                <div>
                  <label className="form-label">From Date</label>
                  <input type="date" value={filters.from_date} onChange={(e) => setFilters({ ...filters, from_date: e.target.value })} className="form-input" />
                </div>
                <div>
                  <label className="form-label">To Date</label>
                  <input type="date" value={filters.to_date} onChange={(e) => setFilters({ ...filters, to_date: e.target.value })} className="form-input" />
                </div>
                <div>
                  <label className="form-label">School</label>
                  <select value={filters.school_id} onChange={(e) => setFilters({ ...filters, school_id: e.target.value })} className="form-select">
                    <option value="">All Schools</option>
                    {filterSchools.map((s) => (
                      <option key={s.id} value={s.id}>{s.fullName || s.full_name || s.code}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="form-label">SAP No</label>
                  <input type="text" value={filters.sap_no} onChange={(e) => setFilters({ ...filters, sap_no: e.target.value })} className="form-input" placeholder="SAP Number" />
                </div>
                <div>
                  <label className="form-label">Name</label>
                  <input type="text" value={filters.name} onChange={(e) => setFilters({ ...filters, name: e.target.value })} className="form-input" placeholder="Student Name" />
                </div>
                <div>
                  <label className="form-label">Status</label>
                  <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })} className="form-select">
                    <option value="">All Statuses</option>
                    <option value="PAYMENT_APPROVED">Payment Approved</option>
                    <option value="IN_PROCESS">In Review</option>
                    <option value="COMPLETED">Completed</option>
                    <option value="REJECTED">Rejected</option>
                    <option value="PAYMENT_REJECTED">Payment Rejected</option>
                  </select>
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <button onClick={handleApplyFilters} className="btn-primary">Apply Filters</button>
                <button onClick={() => { setFilters({ from_date: "", to_date: "", school_id: "", sap_no: "", name: "", status: "" }); fetchVerificationRequests(); }} className="btn-secondary">Reset</button>
              </div>
            </div>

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
                      <th>Remarks</th>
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
                        <td>
                          <div className="flex items-center gap-1.5">
                            <StatusBadge status={req.status} />
                            {req.isResubmission && (
                              <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-orange-100 text-orange-700 border border-orange-300 whitespace-nowrap">
                                Resubmitted{req.resubmissionCount > 1 ? ` (${req.resubmissionCount}x)` : ""}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="max-w-[200px] text-xs text-gray-600">
                          {req.isResubmission && req.resubmissionReason
                            ? <><span className="font-semibold text-orange-600">Resubmission:</span> {req.resubmissionReason}</>
                            : req.status === "REJECTED" && req.rejectionReason ? req.rejectionReason : "-"}
                        </td>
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

        {/* ========== FORWARDED REQUESTS TAB ========== */}
        {activeTab === "forwarded" && (
          <>
            <h1 className="text-2xl font-bold mb-8">Forwarded Requests</h1>
            {forwardedLoading ? (
              <TableSkeleton rows={5} cols={8} />
            ) : forwardedRequests.length === 0 ? (
              <EmptyState title="No forwarded requests" description="Requests forwarded to you will appear here." />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      <th>Forwarded On</th>
                      <th>Name</th>
                      <th>SAP No.</th>
                      <th>School</th>
                      <th>Programme</th>
                      <th>Reason</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {forwardedRequests.map((req, i) => (
                      <tr key={req.id}>
                        <td>{i + 1}</td>
                        <td>{formatDate(req.forwardedDate || req.createdAt)}</td>
                        <td className="font-medium">{req.firstName} {req.lastName}</td>
                        <td>{req.studentNumber}</td>
                        <td>{req.schoolName || "-"}</td>
                        <td>{req.programmeName || "-"}</td>
                        <td className="max-w-xs truncate" title={req.forwardReason || ""}>{req.forwardReason || "-"}</td>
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
              <TableSkeleton rows={5} cols={9} />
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
                      <th>Requests</th>
                      <th>Approved</th>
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
                          <td className="text-center font-medium">{a.totalRequests || 0}</td>
                          <td className="text-center font-medium">{a.approvedRequests || 0}</td>
                          <td>
                            <span className={isApproved ? "status-completed" : isRejected ? "status-rejected" : "status-pending"}>
                              {status}
                            </span>
                          </td>
                          <td className="space-x-1">
                            <button onClick={() => handleViewAgencyDetail(a.id)} className="btn-secondary btn-sm">View Details</button>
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
                            {isSuperAdmin && (
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <button className="btn-secondary btn-sm text-red-600 hover:bg-red-50">Delete</button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Agency?</AlertDialogTitle>
                                    <AlertDialogDescription>
                                      This will permanently delete the agency <strong>{a.organizationName || a.organization_name}</strong> and all their verification requests. This action cannot be undone.
                                    </AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <div className="flex gap-3">
                                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                                    <AlertDialogAction onClick={() => handleDeleteAgency(a.id)} className="btn-destructive">Delete</AlertDialogAction>
                                  </div>
                                </AlertDialogContent>
                              </AlertDialog>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                    {agencies.length === 0 && (
                      <tr><td colSpan={9} className="text-center py-8 text-muted-foreground">No agencies found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}

            {/* Agency Detail Modal */}
            {selectedAgency && (
              <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                <div className="bg-background rounded-lg shadow-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6">
                  <div className="flex items-center justify-between mb-6">
                    <h2 className="text-xl font-bold">Agency Details</h2>
                    <div className="flex gap-2">
                      {!agencyEditMode && (
                        <button onClick={() => setAgencyEditMode(true)} className="btn-primary btn-sm">Edit</button>
                      )}
                      <button onClick={() => { setSelectedAgency(null); setAgencyEditMode(false); }} className="btn-secondary btn-sm">Close</button>
                    </div>
                  </div>
                  {agencyDetailLoading ? (
                    <TableSkeleton rows={5} cols={2} />
                  ) : (
                    <>
                      {(() => {
                        const agencyStatus = selectedAgency.registrationStatus || selectedAgency.status || "Pending";
                        const isEditing = agencyEditMode;
                        return (
                          <div className="space-y-4">
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                              <div>
                                <label className="form-label">Legal Name</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.legalName || agencyEditData.legal_name || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, legalName: e.target.value, legal_name: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.legalName || selectedAgency.legal_name}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Agency Type</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.agencyType || agencyEditData.agency_type || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, agencyType: e.target.value, agency_type: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.agencyType || selectedAgency.agency_type || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Contact First Name</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.contactFirstName || agencyEditData.contact_first_name || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, contactFirstName: e.target.value, contact_first_name: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.contactFirstName || selectedAgency.contact_first_name}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Contact Last Name</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.contactLastName || agencyEditData.contact_last_name || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, contactLastName: e.target.value, contact_last_name: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.contactLastName || selectedAgency.contact_last_name}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Contact Email</label>
                                {isEditing ? (
                                  <input type="email" value={agencyEditData.contactEmail || agencyEditData.contact_email || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, contactEmail: e.target.value, contact_email: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.contactEmail || selectedAgency.contact_email}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Contact Phone</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.contactMobile || agencyEditData.contact_mobile || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, contactMobile: e.target.value, contact_mobile: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.contactMobile || selectedAgency.contact_mobile || selectedAgency.contactPhone || selectedAgency.contact_phone || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Year of Establishment</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.yearOfEstablishment || agencyEditData.year_of_establishment || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, yearOfEstablishment: e.target.value, year_of_establishment: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.yearOfEstablishment || selectedAgency.year_of_establishment || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Registration/License No.</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.registrationLicenseNumber || agencyEditData.registration_license_number || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, registrationLicenseNumber: e.target.value, registration_license_number: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.registrationLicenseNumber || selectedAgency.registration_license_number || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Country of Registration</label>
                                <p className="text-sm">{selectedAgency.countryOfRegistration || selectedAgency.country_of_registration || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">Registered Address</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.registeredAddress || agencyEditData.registered_address || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, registeredAddress: e.target.value, registered_address: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.registeredAddress || selectedAgency.registered_address || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Operational Address</label>
                                {isEditing ? (
                                  <input type="text" value={agencyEditData.operationalAddress || agencyEditData.operational_address || ""} onChange={(e) => setAgencyEditData({ ...agencyEditData, operationalAddress: e.target.value, operational_address: e.target.value })} className="form-input" />
                                ) : (
                                  <p className="text-sm">{selectedAgency.operationalAddress || selectedAgency.operational_address || "-"}</p>
                                )}
                              </div>
                              <div>
                                <label className="form-label">Website</label>
                                <p className="text-sm">{selectedAgency.websiteUrl || selectedAgency.website_url || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">GST Number</label>
                                <p className="text-sm">{selectedAgency.gstNumber || selectedAgency.gst_number || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">PAN Number</label>
                                <p className="text-sm">{selectedAgency.panNumber || selectedAgency.pan_number || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">Contact Designation</label>
                                <p className="text-sm">{selectedAgency.contactDesignation || selectedAgency.contact_designation || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">Alternate Phone</label>
                                <p className="text-sm">{selectedAgency.contactAlternatePhone || selectedAgency.contact_alternate_phone || "-"}</p>
                              </div>
                              <div>
                                <label className="form-label">Status</label>
                                <p className="text-sm">
                                  <span className={agencyStatus === "Approved" ? "status-completed" : agencyStatus === "Rejected" ? "status-rejected" : "status-pending"}>
                                    {agencyStatus}
                                  </span>
                                </p>
                              </div>
                              <div>
                                <label className="form-label">Registration Date</label>
                                <p className="text-sm">{formatDate(selectedAgency.createdAt || selectedAgency.created_at)}</p>
                              </div>
                              {selectedAgency.rejectionRemarks && (
                                <div className="md:col-span-2">
                                  <label className="form-label">Rejection Remarks</label>
                                  <p className="text-sm text-destructive">{selectedAgency.rejectionRemarks}</p>
                                </div>
                              )}
                            </div>

                            {/* ID Proof */}
                            <div className="pt-4 border-t">
                              <label className="form-label font-semibold">ID Proof Document</label>
                              {selectedAgency.idProof ? (
                                <div className="flex items-center gap-3 mt-2">
                                  <span className="text-sm text-muted-foreground">{selectedAgency.idProof.originalName} ({(selectedAgency.idProof.fileSize / 1024).toFixed(1)} KB)</span>
                                  <button
                                    onClick={() => handleViewIdProof(selectedAgency.id, selectedAgency.idProof.id, selectedAgency.idProof.originalName || "id-proof")}
                                    className="btn-primary btn-sm"
                                  >
                                    View
                                  </button>
                                </div>
                              ) : (
                                <p className="text-sm text-muted-foreground mt-1">No ID proof uploaded</p>
                              )}
                            </div>

                            {/* Fee exemption — the ONLY thing that makes an agency's
                                verifications free. Deliberately separate from the
                                self-declared "Agency Type" field above. */}
                            <div className="pt-4 border-t">
                              <label className="form-label font-semibold">Fee Exemption</label>
                              <div className="mt-2 flex flex-wrap items-center gap-3">
                                <span className={selectedAgency.feeExempt ? "status-inprocess" : "status-completed"}>
                                  {selectedAgency.feeExempt ? "Exempt — verifications are free" : "Standard fees apply"}
                                </span>
                                {isSuperAdmin && (
                                  selectedAgency.feeExempt ? (
                                    <button
                                      onClick={() => handleSetFeeExemption(selectedAgency.id, false)}
                                      className="btn-secondary btn-sm"
                                    >
                                      Revoke exemption
                                    </button>
                                  ) : (
                                    <button
                                      onClick={() => handleSetFeeExemption(selectedAgency.id, true)}
                                      className="btn-secondary btn-sm"
                                    >
                                      Grant exemption
                                    </button>
                                  )
                                )}
                              </div>
                              {selectedAgency.feeExempt && selectedAgency.feeExemptReason && (
                                <p className="text-xs text-muted-foreground mt-2">
                                  Reason: {selectedAgency.feeExemptReason}
                                  {selectedAgency.feeExemptGrantedAt
                                    ? ` (granted ${formatDate(selectedAgency.feeExemptGrantedAt)})`
                                    : ""}
                                </p>
                              )}
                              {!isSuperAdmin && (
                                <p className="text-xs text-muted-foreground mt-2">
                                  Only a super admin can change this.
                                </p>
                              )}
                            </div>

                            {/* Verification Request Stats */}
                            {selectedAgency.requestStats && (
                              <div className="pt-4 border-t">
                                <label className="form-label font-semibold">Verification Request Statistics</label>
                                <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mt-2">
                                  <div className="bg-blue-50 rounded-lg p-3 text-center">
                                    <p className="text-2xl font-bold text-blue-700">{selectedAgency.requestStats.totalRequests}</p>
                                    <p className="text-xs text-blue-600">Total Requests</p>
                                  </div>
                                  <div className="bg-green-50 rounded-lg p-3 text-center">
                                    <p className="text-2xl font-bold text-green-700">{selectedAgency.requestStats.approved}</p>
                                    <p className="text-xs text-green-600">Approved</p>
                                  </div>
                                  <div className="bg-red-50 rounded-lg p-3 text-center">
                                    <p className="text-2xl font-bold text-red-700">{selectedAgency.requestStats.rejected}</p>
                                    <p className="text-xs text-red-600">Rejected</p>
                                  </div>
                                  <div className="bg-yellow-50 rounded-lg p-3 text-center">
                                    <p className="text-2xl font-bold text-yellow-700">{selectedAgency.requestStats.inProcess}</p>
                                    <p className="text-xs text-yellow-600">In Process</p>
                                  </div>
                                  <div className="bg-purple-50 rounded-lg p-3 text-center">
                                    <p className="text-2xl font-bold text-purple-700">{selectedAgency.requestStats.pendingReview}</p>
                                    <p className="text-xs text-purple-600">Pending Review</p>
                                  </div>
                                </div>
                              </div>
                            )}

                            {isEditing && (
                              <div className="flex gap-3 pt-4 border-t">
                                <button onClick={handleSaveAgency} disabled={agencySaving} className="btn-primary">
                                  {agencySaving ? "Saving..." : "Save Changes"}
                                </button>
                                <button onClick={() => { setAgencyEditMode(false); setAgencyEditData({ ...selectedAgency }); }} className="btn-secondary">Cancel Edit</button>
                              </div>
                            )}
                          </div>
                        );
                      })()}
                    </>
                  )}
                </div>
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
                                  <button className="btn-secondary btn-sm text-red-600 hover:bg-red-50">Delete</button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>Delete Admin?</AlertDialogTitle>
                                    <AlertDialogDescription>
                                      This will permanently delete the admin <strong>{a.fullName || a.full_name}</strong>. This action cannot be undone.
                                    </AlertDialogDescription>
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

        {/* ========== MASTER DATA MANAGEMENT TAB (Super Admin Only) ========== */}
        {activeTab === "masterData" && isSuperAdmin && (
          <>
            <h1 className="text-2xl font-bold mb-6">Master Data Management</h1>

            {/* Sub-tab navigation */}
            <div className="flex gap-2 mb-6">
              {([
                { key: "schools" as const, label: "Schools" },
                { key: "campuses" as const, label: "Campuses" },
                { key: "programmes" as const, label: "Programmes" },
                { key: "feeRules" as const, label: "Fee Rules" },
              ]).map((st) => (
                <button
                  key={st.key}
                  onClick={() => { setMasterSubTab(st.key); setShowMasterForm(false); setEditingMasterId(null); }}
                  className={`px-3 py-1.5 text-sm font-medium rounded-sm ${masterSubTab === st.key ? "btn-primary" : "btn-secondary"}`}
                >
                  {st.label}
                </button>
              ))}
            </div>

            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold capitalize">{masterSubTab === "feeRules" ? "Fee Rules" : masterSubTab}</h2>
              <button onClick={startMasterCreate} className="btn-primary btn-sm">
                Create New
              </button>
            </div>

            {/* Create/Edit Form */}
            {showMasterForm && (
              <div className="form-section mb-6">
                <h3 className="font-semibold mb-4">{editingMasterId !== null ? "Edit" : "Create"} {masterSubTab === "feeRules" ? "Fee Rule" : masterSubTab.slice(0, -1)}</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {masterSubTab === "schools" && (
                    <>
                      <div>
                        <label className="form-label">Code *</label>
                        <input type="text" value={masterFormData.code || ""} onChange={(e) => setMasterFormData({ ...masterFormData, code: e.target.value })} className="form-input" />
                      </div>
                      <div>
                        <label className="form-label">Full Name *</label>
                        <input type="text" value={masterFormData.full_name || masterFormData.fullName || ""} onChange={(e) => setMasterFormData({ ...masterFormData, full_name: e.target.value })} className="form-input" />
                      </div>
                    </>
                  )}
                  {masterSubTab === "campuses" && (
                    <div>
                      <label className="form-label">Name *</label>
                      <input type="text" value={masterFormData.name || ""} onChange={(e) => setMasterFormData({ ...masterFormData, name: e.target.value })} className="form-input" />
                    </div>
                  )}
                  {masterSubTab === "programmes" && (
                    <>
                      <div>
                        <label className="form-label">Name *</label>
                        <input type="text" value={masterFormData.name || ""} onChange={(e) => setMasterFormData({ ...masterFormData, name: e.target.value })} className="form-input" />
                      </div>
                      <div>
                        <label className="form-label">School</label>
                        <select value={masterFormData.school_id || ""} onChange={(e) => setMasterFormData({ ...masterFormData, school_id: Number(e.target.value) })} className="form-select">
                          <option value="">Select School</option>
                          {filterSchools.map((s) => (
                            <option key={s.id} value={s.id}>{s.fullName || s.full_name || s.code}</option>
                          ))}
                        </select>
                      </div>
                      <div className="md:col-span-2">
                        <label className="form-label">Campuses * (select multiple)</label>
                        <div className="border rounded-sm p-3 max-h-48 overflow-y-auto space-y-2">
                          {masterCampuses.map((c) => {
                            const selectedIds: number[] = masterFormData.campus_ids || (masterFormData.campus_id ? [masterFormData.campus_id] : []);
                            const isChecked = selectedIds.includes(c.id);
                            return (
                              <label key={c.id} className="flex items-center gap-2 cursor-pointer hover:bg-muted/50 px-2 py-1 rounded">
                                <input
                                  type="checkbox"
                                  checked={isChecked}
                                  onChange={(e) => {
                                    let newIds: number[];
                                    if (e.target.checked) {
                                      newIds = [...selectedIds, c.id];
                                    } else {
                                      newIds = selectedIds.filter((id: number) => id !== c.id);
                                    }
                                    setMasterFormData({ ...masterFormData, campus_ids: newIds, campus_id: undefined });
                                  }}
                                  className="rounded"
                                />
                                <span className="text-sm">{c.name}</span>
                              </label>
                            );
                          })}
                          {masterCampuses.length === 0 && (
                            <p className="text-sm text-muted-foreground">No campuses available. Create campuses first.</p>
                          )}
                        </div>
                        {(masterFormData.campus_ids || []).length > 0 && (
                          <p className="text-xs text-muted-foreground mt-1">
                            {(masterFormData.campus_ids || []).length} campus(es) selected
                          </p>
                        )}
                      </div>
                    </>
                  )}
                  {masterSubTab === "feeRules" && (
                    <>
                      <div>
                        <label className="form-label">Request Type</label>
                        <input type="text" value={masterFormData.request_type || masterFormData.requestType || ""} onChange={(e) => setMasterFormData({ ...masterFormData, request_type: e.target.value })} className="form-input" placeholder="e.g. Regular or Urgent" />
                      </div>
                      <div>
                        <label className="form-label">Min Years Ago</label>
                        <input type="number" value={masterFormData.min_years_ago ?? masterFormData.minYearsAgo ?? ""} onChange={(e) => setMasterFormData({ ...masterFormData, min_years_ago: e.target.value ? Number(e.target.value) : null })} className="form-input" placeholder="e.g. 0" />
                      </div>
                      <div>
                        <label className="form-label">Max Years Ago</label>
                        <input type="number" value={masterFormData.max_years_ago ?? masterFormData.maxYearsAgo ?? ""} onChange={(e) => setMasterFormData({ ...masterFormData, max_years_ago: e.target.value ? Number(e.target.value) : null })} className="form-input" placeholder="e.g. 3" />
                      </div>
                      <div>
                        <label className="form-label">Base Amount</label>
                        <input type="number" value={masterFormData.base_amount || masterFormData.baseAmount || ""} onChange={(e) => setMasterFormData({ ...masterFormData, base_amount: Number(e.target.value) })} className="form-input" />
                      </div>
                      <div>
                        <label className="form-label">GST Percentage</label>
                        <input type="number" value={masterFormData.gst_percentage ?? masterFormData.gstPercentage ?? ""} onChange={(e) => setMasterFormData({ ...masterFormData, gst_percentage: Number(e.target.value) })} className="form-input" placeholder="e.g. 18" />
                      </div>
                    </>
                  )}
                </div>
                <div className="flex gap-3 mt-4">
                  <button onClick={editingMasterId !== null ? handleMasterUpdate : handleMasterCreate} className="btn-success">
                    {editingMasterId !== null ? "Update" : "Create"}
                  </button>
                  <button onClick={() => { setShowMasterForm(false); setEditingMasterId(null); setMasterFormData({}); }} className="btn-secondary">Cancel</button>
                </div>
              </div>
            )}

            {masterLoading ? (
              <TableSkeleton rows={5} cols={5} />
            ) : (
              <div className="table-wrapper">
                <table className="portal-table">
                  <thead>
                    <tr>
                      <th>SR.</th>
                      {masterSubTab === "schools" && <><th>Code</th><th>Full Name</th></>}
                      {masterSubTab === "campuses" && <th>Name</th>}
                      {masterSubTab === "programmes" && <><th>Name</th><th>School ID</th><th>Campus ID</th></>}
                      {masterSubTab === "feeRules" && <><th>Request Type</th><th>Min Years</th><th>Max Years</th><th>Base Amount</th><th>GST %</th></>}
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {masterSubTab === "schools" && masterSchools.map((item, i) => (
                      <tr key={item.id}>
                        <td>{i + 1}</td>
                        <td>{item.code}</td>
                        <td>{item.fullName || item.full_name}</td>
                        <td className="space-x-1">
                          <button onClick={() => startMasterEdit(item)} className="btn-secondary btn-sm">Edit</button>
                          <AlertDialog>
                            <AlertDialogTrigger asChild><button className="btn-destructive btn-sm">Delete</button></AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete School?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete this school.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleMasterDelete(item.id)} className="btn-destructive">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {masterSubTab === "campuses" && masterCampuses.map((item, i) => (
                      <tr key={item.id}>
                        <td>{i + 1}</td>
                        <td>{item.name}</td>
                        <td className="space-x-1">
                          <button onClick={() => startMasterEdit(item)} className="btn-secondary btn-sm">Edit</button>
                          <AlertDialog>
                            <AlertDialogTrigger asChild><button className="btn-destructive btn-sm">Delete</button></AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete Campus?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete this campus.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleMasterDelete(item.id)} className="btn-destructive">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {masterSubTab === "programmes" && masterProgrammes.map((item, i) => (
                      <tr key={item.id}>
                        <td>{i + 1}</td>
                        <td>{item.name}</td>
                        <td>{item.schoolId || item.school_id}</td>
                        <td>{item.campusId || item.campus_id}</td>
                        <td className="space-x-1">
                          <button onClick={() => startMasterEdit(item)} className="btn-secondary btn-sm">Edit</button>
                          <AlertDialog>
                            <AlertDialogTrigger asChild><button className="btn-destructive btn-sm">Delete</button></AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete Programme?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete this programme.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleMasterDelete(item.id)} className="btn-destructive">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {masterSubTab === "feeRules" && masterFeeRules.map((item, i) => (
                      <tr key={item.id}>
                        <td>{i + 1}</td>
                        <td>{item.requestType || item.request_type}</td>
                        <td>{item.minYearsAgo ?? item.min_years_ago ?? "-"}</td>
                        <td>{item.maxYearsAgo ?? item.max_years_ago ?? "-"}</td>
                        <td>{item.baseAmount || item.base_amount}</td>
                        <td>{item.gstPercentage ?? item.gst_percentage ?? item.gstPercent ?? item.gst_percent}%</td>
                        <td className="space-x-1">
                          <button onClick={() => startMasterEdit(item)} className="btn-secondary btn-sm">Edit</button>
                          <AlertDialog>
                            <AlertDialogTrigger asChild><button className="btn-destructive btn-sm">Delete</button></AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete Fee Rule?</AlertDialogTitle>
                                <AlertDialogDescription>This will permanently delete this fee rule.</AlertDialogDescription>
                              </AlertDialogHeader>
                              <div className="flex gap-3">
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction onClick={() => handleMasterDelete(item.id)} className="btn-destructive">Delete</AlertDialogAction>
                              </div>
                            </AlertDialogContent>
                          </AlertDialog>
                        </td>
                      </tr>
                    ))}
                    {((masterSubTab === "schools" && masterSchools.length === 0) ||
                      (masterSubTab === "campuses" && masterCampuses.length === 0) ||
                      (masterSubTab === "programmes" && masterProgrammes.length === 0) ||
                      (masterSubTab === "feeRules" && masterFeeRules.length === 0)) && (
                      <tr><td colSpan={10} className="text-center py-8 text-muted-foreground">No {masterSubTab === "feeRules" ? "fee rules" : masterSubTab} found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </main>
      <PortalFooter />
      {viewerElement}
    </div>
  );
};

export default AdminDashboardPage;
