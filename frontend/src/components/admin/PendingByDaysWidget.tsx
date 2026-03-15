import React from "react";
import { Clock, AlertCircle } from "lucide-react";

interface PendingByDaysProps {
  data?: {
    pending_7_days?: number;
    pending_14_days?: number;
    pending_30_days?: number;
  };
  loading?: boolean;
}

export const PendingByDaysWidget: React.FC<PendingByDaysProps> = ({
  data,
  loading,
}) => {
  if (loading) {
    return (
      <div className="bg-white border border-border rounded-lg p-6 shadow-sm animate-pulse">
        <div className="h-40 bg-gray-200 rounded" />
      </div>
    );
  }

  const pending7 = data?.pending_7_days || 0;
  const pending14 = data?.pending_14_days || 0;
  const pending30 = data?.pending_30_days || 0;

  const getStatusColor = (days: number) => {
    if (days > 20) return "bg-red-50 border-l-4 border-l-red-500";
    if (days > 10) return "bg-yellow-50 border-l-4 border-l-yellow-500";
    return "bg-green-50 border-l-4 border-l-green-500";
  };

  return (
    <div className={`${getStatusColor(pending30)} rounded-lg p-6 shadow-sm`}>
      <div className="flex items-center gap-2 mb-6">
        <Clock className="w-5 h-5 text-primary" />
        <h3 className="text-lg font-semibold">Pending by Days</h3>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="bg-white rounded-lg p-4 border border-border">
          <p className="text-sm text-muted-foreground font-medium">Last 7 Days</p>
          <p className="text-3xl font-bold text-warning mt-2">{pending7}</p>
          <p className="text-xs text-muted-foreground mt-1">Pending</p>
        </div>

        <div className="bg-white rounded-lg p-4 border border-border">
          <p className="text-sm text-muted-foreground font-medium">Last 14 Days</p>
          <p className="text-3xl font-bold text-primary mt-2">{pending14}</p>
          <p className="text-xs text-muted-foreground mt-1">Pending</p>
        </div>

        <div className="bg-white rounded-lg p-4 border border-border">
          <p className="text-sm text-muted-foreground font-medium">Last 30 Days</p>
          <p className="text-3xl font-bold text-destructive mt-2">{pending30}</p>
          <p className="text-xs text-muted-foreground mt-1">Pending</p>
        </div>
      </div>

      {pending30 > 20 && (
        <div className="mt-4 p-3 bg-red-100 border border-red-300 rounded-lg flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-red-600 flex-shrink-0 mt-0.5" />
          <p className="text-xs text-red-800 font-medium">
            High number of pending verifications over 30 days. Priority review recommended.
          </p>
        </div>
      )}
    </div>
  );
};

export default PendingByDaysWidget;
