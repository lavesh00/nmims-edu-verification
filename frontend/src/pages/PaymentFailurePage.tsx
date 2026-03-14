import { useNavigate, useSearchParams } from "react-router-dom";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const PaymentFailurePage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const vid = searchParams.get("vid") || "";

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 flex items-center justify-center py-12">
        <div className="max-w-lg w-full mx-4 form-section text-center">
          <div className="w-20 h-20 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-6">
            <span className="text-4xl">&#10007;</span>
          </div>
          <h1 className="text-2xl font-bold mb-2 text-destructive">Payment Failed</h1>
          <p className="text-muted-foreground mb-6">
            Your payment could not be processed. No amount has been deducted from your account.
            You can try again to complete the payment.
          </p>

          <div className="note-box mb-6">
            <p className="text-sm">
              If any amount was deducted, it will be refunded within 5-7 business days.
              For assistance, contact the NMIMS verification portal support.
            </p>
          </div>

          <div className="flex gap-3 justify-center">
            <button onClick={() => navigate("/verify-document")} className="btn-primary">Try Again</button>
            <button onClick={() => navigate("/")} className="btn-secondary">Back to Home</button>
          </div>
        </div>
      </main>
      <PortalFooter />
    </div>
  );
};

export default PaymentFailurePage;
