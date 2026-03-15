import React from "react";
import { AlertCircle, Clock } from "lucide-react";

interface PendingVerificationsProps {
  data?: {
    pending_7_days?: number;
    pending_14_days?: number;
    pending_30_days?: number;
  };
  loading?: boolean;
}

export const PendingVerificationsWidget: React.FC<
  PendingVerificationsProps
> = ({ data, loading }) => {
  if (loading) {
    return (
      <div className="bg-white border border-border rounded-lg p-6 shadow-sm animate-pulse">
        <div className="h-32 bg-gray-200 rounded" />
      </div>
    );
  }

  const pending7 = data?.pending_7_days || 0;
  const pending14 = data?.pending_14_days || 0;
  const pending30 = data?.pending_30_days || 0;

  const getAlertLevel = (count: number) => {
    if (count > 20) return "high";
    if (count > 10) return "medium";
    return "low";
  };

  const alertLevel = getAlertLevel(pending30);

  return (
    <div className={`border-l-4 rounded-lg p-6 shadow-sm ${
      alertLevel === "high"
        ? "border-l-destructive bg-red-50"
        : alertLevel === "medium"
        ? "border-l-warning bg-yellow-50"
        : "border-l-success bg-green-50"
    }`}>
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <AlertCircle className={`w-5 h-5 ${
              alertLevel === "high"
                ? "text-destructive"
                : alertLevel === "medium"
                ? "text-warning"
                : "text-success"
            }`} />
            <h3 className="text-lg font-semibold">Pending Verifications</h3>
          </div>
          <p className="text-sm text-muted-foreground">Requests awaiting approval</p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="bg-white rounded-lg p-3 border border-border/50">
          <p className="text-xs text-muted-foreground mb-1">Last 7 Days</p>
          <p className="text-2xl font-bold text-warning">{pending7}</p>
        </div>
        <div className="bg-white rounded-lg p-3 border border-border/50">
          <p className="text-xs text-muted-foreground mb-1">Last 14 Days</p>
          <p className="text-2xl font-bold text-primary">{pending14}</p>
        </div>
        <div className="bg-white rounded-lg p-3 border border-border/50">
          <p className="text-xs text-muted-foreground mb-1">Last 30 Days</p>
          <p className="text-2xl font-bold text-destructive">{pending30}</p>
        </div>
      </div>

      {pending30 > 20 && (
        <div className="mt-4 p-3 bg-red-100 border border-red-200 rounded-lg">
          <p className="text-xs text-destructive font-medium">
            <Clock className="w-3 h-3 inline mr-1" />
            ⚠️ High number of pending verifications. Consider prioritizing reviews.
          </p>
        </div>
      )}
    </div>
  );
};

export default PendingVerificationsWidget;
