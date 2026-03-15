import React, { useState } from "react";
import { Calendar } from "lucide-react";

interface DateFilterProps {
  onFilter: (fromDate: string, toDate: string) => void;
  loading?: boolean;
}

export const DateFilter: React.FC<DateFilterProps> = ({ onFilter, loading }) => {
  const today = new Date();
  const thirtyDaysAgo = new Date(today.getTime() - 30 * 24 * 60 * 60 * 1000);

  const formatDate = (date: Date) => date.toISOString().split("T")[0];

  const [fromDate, setFromDate] = useState(formatDate(thirtyDaysAgo));
  const [toDate, setToDate] = useState(formatDate(today));

  const handleFilter = () => {
    onFilter(fromDate, toDate);
  };

  const handleReset = () => {
    const newFrom = formatDate(thirtyDaysAgo);
    const newTo = formatDate(today);
    setFromDate(newFrom);
    setToDate(newTo);
    onFilter(newFrom, newTo);
  };

  return (
    <div className="bg-white border border-border rounded-lg p-4 shadow-sm">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div className="flex items-center gap-2">
          <Calendar className="w-5 h-5 text-primary" />
          <span className="text-sm font-semibold">Filter by Date Range</span>
        </div>

        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2">
            <label className="text-sm font-medium">From:</label>
            <input
              type="date"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
              disabled={loading}
              className="px-3 py-2 border border-border rounded-lg text-sm disabled:opacity-50"
            />
          </div>

          <div className="flex items-center gap-2">
            <label className="text-sm font-medium">To:</label>
            <input
              type="date"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
              disabled={loading}
              className="px-3 py-2 border border-border rounded-lg text-sm disabled:opacity-50"
            />
          </div>

          <div className="flex gap-2">
            <button
              onClick={handleFilter}
              disabled={loading}
              className="px-4 py-2 bg-primary text-white rounded-lg text-sm font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
            >
              {loading ? "Filtering..." : "Filter"}
            </button>
            <button
              onClick={handleReset}
              disabled={loading}
              className="px-4 py-2 bg-secondary text-foreground rounded-lg text-sm font-medium hover:bg-secondary/80 disabled:opacity-50 transition-colors"
            >
              Reset
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DateFilter;
