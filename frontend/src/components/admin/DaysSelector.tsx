import React from "react";
import { Calendar } from "lucide-react";

interface DaysSelectorProps {
  selectedDays: number;
  onDaysChange: (days: number) => void;
  loading?: boolean;
}

export const DaysSelector: React.FC<DaysSelectorProps> = ({
  selectedDays,
  onDaysChange,
  loading,
}) => {
  const dayOptions = [
    { label: "Last 7 Days", value: 7 },
    { label: "Last 14 Days", value: 14 },
    { label: "Last 30 Days", value: 30 },
  ];

  return (
    <div className="flex items-center gap-3">
      <div className="flex items-center gap-2">
        <Calendar className="w-5 h-5 text-primary" />
        <span className="text-sm font-semibold">Period:</span>
      </div>
      <div className="flex gap-2">
        {dayOptions.map((option) => (
          <button
            key={option.value}
            onClick={() => onDaysChange(option.value)}
            disabled={loading}
            className={`px-4 py-2 text-sm font-medium rounded-lg transition-all disabled:opacity-50 ${
              selectedDays === option.value
                ? "bg-primary text-white shadow-md"
                : "bg-white border border-border text-foreground hover:bg-gray-50"
            }`}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
};

export default DaysSelector;
