import { TrendingUp } from "lucide-react";

interface KPICardProps {
  title: string;
  value: string | number;
  icon?: React.ReactNode;
  color?: "primary" | "success" | "warning";
}

const colorClasses = {
  primary: "border-l-4 border-l-primary bg-gradient-to-br from-red-50 to-white",
  success: "border-l-4 border-l-success bg-gradient-to-br from-green-50 to-white",
  warning: "border-l-4 border-l-warning bg-gradient-to-br from-yellow-50 to-white",
};

export const KPICard: React.FC<KPICardProps> = ({
  title,
  value,
  icon,
  color = "primary",
}) => (
  <div className={`${colorClasses[color]} rounded-lg p-6 shadow-sm`}>
    <div className="flex items-center justify-between">
      <div>
        <p className="text-sm font-medium text-muted-foreground">{title}</p>
        <p className="text-3xl font-bold mt-2 text-foreground">{value}</p>
      </div>
      {icon && <div className="text-3xl opacity-50">{icon}</div>}
    </div>
  </div>
);

export const KPICardsGrid: React.FC<{
  total?: number;
  pending?: number;
  revenue?: number;
  loading?: boolean;
}> = ({ total, pending, revenue, loading }) => {
  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="h-20 bg-gray-200 rounded-lg animate-pulse" />
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
      <KPICard
        title="Total Requests"
        value={total || 0}
        icon={<TrendingUp />}
      />
      <KPICard
        title="Pending Approvals"
        value={pending || 0}
        color="warning"
      />
      <KPICard
        title="Revenue Collected"
        value={`₹${(revenue || 0).toLocaleString()}`}
        color="success"
      />
    </div>
  );
};
