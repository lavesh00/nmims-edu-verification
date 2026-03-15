import React from "react";
import {
  LineChart,
  Line,
  PieChart,
  Pie,
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

const COLORS = {
  primary: "#CF0015",
  success: "#2d9c5c",
  warning: "#ffc107",
  info: "#3b82f6",
  secondary: "#7c8799",
  red: "#ff6b6b",
};

interface ChartContainerProps {
  title: string;
  children: React.ReactNode;
}

const ChartContainer: React.FC<ChartContainerProps> = ({ title, children }) => (
  <div className="bg-white border border-border rounded-lg p-6 shadow-sm">
    <h3 className="text-lg font-semibold mb-4 text-foreground">{title}</h3>
    {children}
  </div>
);

export const DailyTrendChart: React.FC<{
  data?: Array<{ date: string; count: number }>;
  loading?: boolean;
}> = ({ data = [], loading }) => {
  if (loading) {
    return (
      <ChartContainer title="Requests Trend (Last 30 Days)">
        <div className="h-64 bg-gray-100 rounded animate-pulse" />
      </ChartContainer>
    );
  }

  return (
    <ChartContainer title="Requests Trend (Last 30 Days)">
      <ResponsiveContainer width="100%" height={250}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 12 }}
            tickFormatter={(d) => new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}
          />
          <YAxis />
          <Tooltip />
          <Line type="monotone" dataKey="count" stroke={COLORS.primary} strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartContainer>
  );
};

export const StatusDistributionChart: React.FC<{
  data?: Array<{ status: string; count: number }>;
  loading?: boolean;
}> = ({ data = [], loading }) => {
  if (loading) {
    return (
      <ChartContainer title="Request Status Distribution">
        <div className="h-64 bg-gray-100 rounded animate-pulse" />
      </ChartContainer>
    );
  }

  const statusColors: { [key: string]: string } = {
    COMPLETED: COLORS.success,
    REJECTED: COLORS.red,
    PENDING_PAYMENT_APPROVAL: COLORS.warning,
    IN_REVIEW: COLORS.info,
    PENDING: COLORS.secondary,
  };

  const statusLabels: { [key: string]: string } = {
    COMPLETED: "Completed",
    REJECTED: "Rejected",
    PENDING_PAYMENT_APPROVAL: "Pending Payment",
    IN_REVIEW: "In Review",
    PENDING: "Pending",
  };

  const chartData = data.map((item) => ({
    name: statusLabels[item.status] || item.status,
    value: item.count,
    fill: statusColors[item.status] || COLORS.primary,
  }));

  const totalRequests = chartData.reduce((sum, item) => sum + item.value, 0);

  return (
    <ChartContainer title="Request Status Distribution">
      <ResponsiveContainer width="100%" height={300}>
        <PieChart>
          <Pie
            data={chartData}
            cx="50%"
            cy="50%"
            labelLine={true}
            label={({ name, value }) => {
              const percent = totalRequests > 0 ? ((value / totalRequests) * 100).toFixed(0) : 0;
              return `${name}: ${value} (${percent}%)`;
            }}
            outerRadius={90}
            dataKey="value"
          >
            {chartData.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={entry.fill} />
            ))}
          </Pie>
          <Tooltip formatter={(value: number) => [`${value} requests`, "Count"]} />
          <Legend verticalAlign="bottom" height={36} />
        </PieChart>
      </ResponsiveContainer>
    </ChartContainer>
  );
};

export const PendingVsCompletedChart: React.FC<{
  pending?: number;
  completed?: number;
  rejected?: number;
  loading?: boolean;
}> = ({ pending = 0, completed = 0, rejected = 0, loading }) => {
  if (loading) {
    return (
      <ChartContainer title="Pending vs Completed Reviews">
        <div className="h-64 bg-gray-100 rounded animate-pulse" />
      </ChartContainer>
    );
  }

  const chartData = [
    { name: "Pending", value: pending, fill: COLORS.warning },
    { name: "Completed", value: completed, fill: COLORS.success },
    { name: "Rejected", value: rejected, fill: COLORS.red },
  ];

  return (
    <ChartContainer title="Pending vs Completed Reviews">
      <ResponsiveContainer width="100%" height={250}>
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="name" />
          <YAxis />
          <Tooltip />
          <Bar dataKey="value" fill={COLORS.primary} radius={[8, 8, 0, 0]}>
            {chartData.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={entry.fill} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartContainer>
  );
};
