import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const VerificationSuccessPage = () => {
  const navigate = useNavigate();
  const [trackingNumber, setTrackingNumber] = useState("");
  const [trackingEmail, setTrackingEmail] = useState("");

  useEffect(() => {
    const tn = sessionStorage.getItem("trackingNumber") || "";
    const te = sessionStorage.getItem("trackingEmail") || "";
    setTrackingNumber(tn);
    setTrackingEmail(te);

    // Clean up sessionStorage on unmount so this page can't be revisited
    return () => {
      sessionStorage.removeItem("trackingNumber");
      sessionStorage.removeItem("trackingEmail");
      sessionStorage.removeItem("verificationRequestId");
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-2xl mx-auto w-full px-6 py-12">
        <div className="text-center">
          <div className="w-20 h-20 bg-success/20 rounded-full flex items-center justify-center mx-auto mb-6">
            <span className="text-4xl">&#10003;</span>
          </div>
          <h2 className="text-2xl font-bold mb-2">Application Submitted Successfully!</h2>
          <p className="text-muted-foreground mb-8">Your verification request has been submitted and payment processed.</p>
        </div>

        {/* Tracking Number Card */}
        {trackingNumber && (
          <div className="bg-primary/5 border-2 border-primary/30 rounded-lg p-6 mb-8 text-center">
            <p className="text-sm text-primary mb-2">Your Tracking Number</p>
            <p className="text-3xl font-bold text-foreground tracking-wider mb-3">{trackingNumber}</p>
            <p className="text-sm text-muted-foreground">
              A tracking link has been sent to <strong>{trackingEmail}</strong>.
              Use that email to track your application status anytime.
            </p>
          </div>
        )}

        {/* Status Info */}
        <div className="form-section">
          <h3 className="font-semibold mb-3">What happens next?</h3>
          <ol className="list-decimal list-inside space-y-2 text-sm text-muted-foreground">
            <li>Your payment will be verified by the Accounts Department.</li>
            <li>Once payment is approved, your documents will be forwarded to the Examination Department.</li>
            <li>The Examination Department will verify your educational credentials.</li>
            <li>You will receive the verification report at your email once completed.</li>
          </ol>
        </div>

        <div className="note-box mb-6">
          <p className="text-sm text-muted-foreground">
            Please check your email (<strong>{trackingEmail}</strong>) for the tracking link.
            If you don't see it, check your spam folder.
          </p>
        </div>

        <div className="flex justify-center gap-4">
          <button
            onClick={() => navigate("/")}
            className="btn-primary px-8"
          >
            Return to Home
          </button>
        </div>
      </main>
      <PortalFooter />
    </div>
  );
};

export default VerificationSuccessPage;
