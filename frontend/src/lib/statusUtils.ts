/** Shared status display utilities — single source of truth for all pages. */

export function getStatusClass(status: string): string {
  switch (status) {
    case "COMPLETED":
      return "status-completed";
    case "REJECTED":
    case "PAYMENT_REJECTED":
      return "status-rejected";
    case "IN_PROCESS":
      return "status-inprocess";
    case "PENDING_PAYMENT_APPROVAL":
      return "status-payment-pending";
    case "PAYMENT_APPROVED":
      return "status-completed";
    default:
      return "status-pending";
  }
}

export function getStatusDisplay(status: string): string {
  switch (status) {
    case "PENDING_PAYMENT_APPROVAL":
      return "Payment Pending";
    case "PAYMENT_APPROVED":
      return "Payment Approved";
    case "PAYMENT_REJECTED":
      return "Payment Rejected";
    case "IN_PROCESS":
      return "In Review";
    case "COMPLETED":
      return "Completed";
    case "REJECTED":
      return "Rejected";
    default:
      return status || "Pending";
  }
}

export function formatDate(dateString: string): string {
  if (!dateString) return "-";
  const date = new Date(dateString);
  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}
