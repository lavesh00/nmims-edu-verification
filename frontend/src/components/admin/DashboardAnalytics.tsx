import { useState, useEffect } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
  BarChart, Bar,
} from "recharts";
import { adminApi } from "@/api/admin";
import { toast } from "@/hooks/use-toast";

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

type DatePreset = "overall" | "today" | "7days" | "14days" | "30days" | "custom";

interface Analytics {
  kpi: {
    totalRequests: number;
    pendingRequests: number;
    approvedRequests: number;
    rejectedRequests: number;
    inProcessRequests: number;
    totalRevenue: number;
  };
  statusDistribution: { status: string; count: number }[];
  dailyTrend: { date: string; count: number }[];
}

interface PendingBuckets {
  last7Days: number;
  days8to14: number;
  days15to30: number;
  olderThan30: number;
}

const DashboardAnalytics = () => {
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [pendingBuckets, setPendingBuckets] = useState<PendingBuckets | null>(null);
  const [loading, setLoading] = useState(true);
  const [datePreset, setDatePreset] = useState<DatePreset>("overall");
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");

  const getDateParams = (): { from_date?: string; to_date?: string } => {
    const today = new Date().toISOString().split("T")[0];
    switch (datePreset) {
      case "today":
        return { from_date: today, to_date: today };
      case "7days": {
        const d = new Date(); d.setDate(d.getDate() - 7);
        return { from_date: d.toISOString().split("T")[0], to_date: today };
      }
      case "14days": {
        const d = new Date(); d.setDate(d.getDate() - 14);
        return { from_date: d.toISOString().split("T")[0], to_date: today };
      }
      case "30days": {
        const d = new Date(); d.setDate(d.getDate() - 30);
        return { from_date: d.toISOString().split("T")[0], to_date: today };
      }
      case "custom":
        return { from_date: customFrom || undefined, to_date: customTo || undefined };
      default:
        return {};
    }
  };

  const fetchData = async () => {
    setLoading(true);
    try {
      const params = getDateParams();
      const [analyticsRes, pendingRes] = await Promise.all([
        adminApi.getDashboardAnalytics(params),
        adminApi.getPendingByDays(),
      ]);
      setAnalytics(analyticsRes);
      setPendingBuckets(pendingRes);
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to load analytics", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (datePreset !== "custom") fetchData();
  }, [datePreset]);

  const handleCustomApply = () => {
    if (customFrom && customTo) fetchData();
  };

  const kpi = analytics?.kpi;
  const presets: { key: DatePreset; label: string }[] = [
    { key: "overall", label: "Overall" },
    { key: "today", label: "Today" },
    { key: "7days", label: "7 Days" },
    { key: "14days", label: "14 Days" },
    { key: "30days", label: "30 Days" },
    { key: "custom", label: "Custom" },
  ];

  const pieData = (analytics?.statusDistribution || [])
    .filter(s => s.status !== "PENDING_PAYMENT")
    .map(s => ({
      name: STATUS_LABELS[s.status] || s.status,
      value: s.count,
      color: STATUS_COLORS[s.status] || "#94a3b8",
    }));

  const barData = [
    { name: "Pending", value: kpi?.pendingRequests || 0, fill: "#f59e0b" },
    { name: "Completed", value: kpi?.approvedRequests || 0, fill: "#22c55e" },
    { name: "Rejected", value: kpi?.rejectedRequests || 0, fill: "#ef4444" },
  ];

  if (loading && !analytics) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="bg-white rounded-lg shadow-sm border p-6 animate-pulse">
              <div className="h-4 bg-gray-200 rounded w-24 mb-3"></div>
              <div className="h-8 bg-gray-200 rounded w-16"></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Date Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {presets.map(p => (
          <button
            key={p.key}
            onClick={() => setDatePreset(p.key)}
            className={`px-4 py-2 text-sm font-medium rounded-md transition-colors ${
              datePreset === p.key
                ? "bg-[#8B0000] text-white shadow-sm"
                : "bg-white text-gray-700 border border-gray-300 hover:bg-gray-50"
            }`}
          >
            {p.label}
          </button>
        ))}
        {datePreset === "custom" && (
          <div className="flex items-center gap-2 ml-2">
            <input type="date" value={customFrom} onChange={e => setCustomFrom(e.target.value)}
              className="form-input text-sm py-1.5" />
            <span className="text-sm text-gray-500">to</span>
            <input type="date" value={customTo} onChange={e => setCustomTo(e.target.value)}
              className="form-input text-sm py-1.5" />
            <button onClick={handleCustomApply} className="btn-primary btn-sm">Apply</button>
          </div>
        )}
      </div>

      {/* KPI Cards */}
      <h2 className="text-xl font-bold">Quick Overview</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        <KPICard label="Total Requests" value={kpi?.totalRequests || 0} color="#8B0000" icon="📊" />
        <KPICard label="Completed Count" value={kpi?.approvedRequests || 0} color="#22c55e" icon="✅" />
        <KPICard label="Pending Count" value={kpi?.pendingRequests || 0} color="#f59e0b" icon="⏳" />
        <KPICard label="Rejected Count" value={kpi?.rejectedRequests || 0} color="#ef4444" icon="❌" />
        <KPICard label="In Process Count" value={kpi?.inProcessRequests || 0} color="#3b82f6" icon="🔄" />
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        <KPICard label="Revenue Collected" value={`₹${(kpi?.totalRevenue || 0).toLocaleString("en-IN")}`} color="#16a34a" icon="💰" />
      </div>

      {/* Pending by Days */}
      {pendingBuckets && (
        <>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <span>⏱</span> Pending by Days
          </h2>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <PendingCard label="Last 7 Days" value={pendingBuckets.last7Days} color="#22c55e" />
            <PendingCard label="8-14 Days" value={pendingBuckets.days8to14} color="#f59e0b" />
            <PendingCard label="15-30 Days" value={pendingBuckets.days15to30} color="#f97316" />
            <PendingCard label="30+ Days" value={pendingBuckets.olderThan30} color="#ef4444" />
          </div>
        </>
      )}

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Daily Trend */}
        <div className="bg-white rounded-lg shadow-sm border p-5">
          <h3 className="font-semibold text-gray-800 mb-4">
            Requests Trend {datePreset === "overall" ? "(Last 30 Days)" : ""}
          </h3>
          {(analytics?.dailyTrend || []).length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={analytics?.dailyTrend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="date" tickFormatter={d => { const dt = new Date(d); return `${dt.getDate()} ${dt.toLocaleString("default", { month: "short" })}`; }} tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip labelFormatter={d => new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })} />
                <Line type="monotone" dataKey="count" stroke="#8B0000" strokeWidth={2} dot={{ r: 3 }} name="Requests" />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[250px] flex items-center justify-center text-gray-400">No data for this period</div>
          )}
        </div>

        {/* Status Distribution Pie */}
        <div className="bg-white rounded-lg shadow-sm border p-5">
          <h3 className="font-semibold text-gray-800 mb-4">Request Status Distribution</h3>
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={pieData} cx="50%" cy="50%" outerRadius={90} dataKey="value" label={({ name, value, percent }) => `${name}: ${value} (${(percent * 100).toFixed(0)}%)`} labelLine={true}>
                  {pieData.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Legend />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[250px] flex items-center justify-center text-gray-400">No data for this period</div>
          )}
        </div>
      </div>

      {/* Bar Chart - Full Width */}
      <div className="bg-white rounded-lg shadow-sm border p-5">
        <h3 className="font-semibold text-gray-800 mb-4">Pending vs Completed Reviews</h3>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={barData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis dataKey="name" tick={{ fontSize: 12 }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
            <Tooltip />
            <Bar dataKey="value" radius={[4, 4, 0, 0]}>
              {barData.map((entry, i) => (
                <Cell key={i} fill={entry.fill} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

// --- Sub-components ---

const KPICard = ({ label, value, color, icon }: { label: string; value: number | string; color: string; icon: string }) => (
  <div className="bg-white rounded-lg shadow-sm border p-5 relative overflow-hidden">
    <div className="absolute left-0 top-0 bottom-0 w-1" style={{ backgroundColor: color }}></div>
    <div className="ml-2">
      <p className="text-sm text-gray-500 mb-1">{label}</p>
      <div className="flex items-center gap-2">
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <span className="text-lg">{icon}</span>
      </div>
    </div>
  </div>
);

const PendingCard = ({ label, value, color }: { label: string; value: number; color: string }) => (
  <div className="bg-white rounded-lg shadow-sm border p-4">
    <p className="text-sm text-gray-500 mb-1">{label}</p>
    <p className="text-2xl font-bold" style={{ color }}>{value}</p>
    <p className="text-xs text-gray-400">Pending</p>
  </div>
);

export default DashboardAnalytics;
