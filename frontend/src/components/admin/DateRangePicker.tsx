import React, { useState } from "react";
import { Calendar, X } from "lucide-react";

interface DateRangePickerProps {
  onDateChange: (fromDate: string, toDate: string) => void;
  disabled?: boolean;
}

export const DateRangePicker: React.FC<DateRangePickerProps> = ({
  onDateChange,
  disabled = false,
}) => {
  const today = new Date();
  const thirtyDaysAgo = new Date(today.getTime() - 30 * 24 * 60 * 60 * 1000);

  const formatDate = (date: Date) => date.toISOString().split("T")[0];

  const [fromDate, setFromDate] = useState(formatDate(thirtyDaysAgo));
  const [toDate, setToDate] = useState(formatDate(today));
  const [showPicker, setShowPicker] = useState(false);

  const handleApply = () => {
    onDateChange(fromDate, toDate);
    setShowPicker(false);
  };

  const handleReset = () => {
    setFromDate(formatDate(thirtyDaysAgo));
    setToDate(formatDate(today));
    onDateChange(formatDate(thirtyDaysAgo), formatDate(today));
    setShowPicker(false);
  };

  const formatDisplayDate = (date: string) => {
    const d = new Date(date);
    return d.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  return (
    <div className="relative">
      <button
        onClick={() => setShowPicker(!showPicker)}
        disabled={disabled}
        className="flex items-center gap-2 px-4 py-2 border border-border rounded-lg text-sm font-medium hover:bg-secondary disabled:opacity-50 transition-colors"
      >
        <Calendar className="w-4 h-4" />
        <span>
          {formatDisplayDate(fromDate)} - {formatDisplayDate(toDate)}
        </span>
      </button>

      {showPicker && (
        <div className="absolute top-full mt-2 right-0 bg-white border border-border rounded-lg shadow-lg p-4 z-50 w-80">
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">From Date</label>
              <input
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className="form-input w-full"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">To Date</label>
              <input
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className="form-input w-full"
              />
            </div>
            <div className="flex gap-2 justify-end">
              <button
                onClick={handleReset}
                className="btn-secondary btn-sm"
              >
                Reset
              </button>
              <button
                onClick={handleApply}
                className="btn-primary btn-sm"
              >
                Apply
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default DateRangePicker;
