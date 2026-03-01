import { useState } from "react";
import { toast } from "@/hooks/use-toast";
import { useNavigate } from "react-router-dom";
import { paymentApi } from "@/api/payments";

interface RazorpayModalProps {
  open: boolean;
  onClose: () => void;
  requestId: string;
}

const RazorpayModal = ({
  open,
  onClose,
  requestId,
}: RazorpayModalProps) => {
  const navigate = useNavigate();
  const [processing, setProcessing] = useState(false);

  const handlePaymentSuccess = async () => {
    setProcessing(true);
    try {
      // Initiate payment via API
      await paymentApi.initiate({
        verificationId: requestId,
        paymentMethod: "Card",
      });

      // Simulate callback (success)
      await paymentApi.callback({
        verificationId: requestId,
        transactionId: `TXN-${Date.now()}`,
        status: "completed",
        bankDetails: "Payment Gateway",
      });

      toast({
        title: "Payment Successful",
        description:
          "Payment has been received and forwarded to the Accounts Department for validation.",
      });

      onClose();
      navigate(`/verification-success?id=${requestId}`);
    } catch (err: any) {
      toast({
        title: "Payment Failed",
        description: err.message || "Payment could not be processed",
        variant: "destructive",
      });
    } finally {
      setProcessing(false);
    }
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
      <div className="bg-white w-[420px] p-6 rounded shadow-lg">
        <h3 className="text-lg font-semibold mb-2">
          Razorpay Secure Payment (Simulation)
        </h3>

        <p className="text-sm text-muted-foreground mb-4">
          Complete payment to proceed with Education Verification.
        </p>

        <div className="space-y-3">
          <button
            onClick={handlePaymentSuccess}
            disabled={processing}
            className="btn-primary w-full disabled:opacity-50"
          >
            {processing ? "Processing..." : "Pay via UPI / Card / Net Banking"}
          </button>

          <button
            onClick={onClose}
            disabled={processing}
            className="btn-secondary w-full"
          >
            Cancel
          </button>
        </div>

        <p className="text-xs text-muted-foreground mt-4">
          * This is a simulated payment gateway for academic prototype
          demonstration only.
        </p>
      </div>
    </div>
  );
};

export default RazorpayModal;
