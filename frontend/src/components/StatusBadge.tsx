import { getStatusClass, getStatusDisplay } from "@/lib/statusUtils";

interface StatusBadgeProps {
  status: string;
  className?: string;
}

const StatusBadge = ({ status, className = "" }: StatusBadgeProps) => (
  <span className={`${getStatusClass(status)} ${className}`}>
    {getStatusDisplay(status)}
  </span>
);

export default StatusBadge;
