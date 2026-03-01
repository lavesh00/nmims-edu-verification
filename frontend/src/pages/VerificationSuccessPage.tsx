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
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-2xl mx-auto w-full px-6 py-12">
        <div className="text-center">
          <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-6">
            <span className="text-4xl">&#10003;</span>
          </div>
          <h2 className="text-2xl font-bold mb-2">Application Submitted Successfully!</h2>
          <p className="text-gray-600 mb-8">Your verification request has been submitted and payment processed.</p>
        </div>

        {/* Tracking Number Card */}
        {trackingNumber && (
          <div className="bg-blue-50 border-2 border-blue-300 rounded-lg p-6 mb-8 text-center">
            <p className="text-sm text-blue-700 mb-2">Your Tracking Number</p>
            <p className="text-3xl font-bold text-blue-900 tracking-wider mb-3">{trackingNumber}</p>
            <p className="text-sm text-blue-600">
              Save this number! You can use it with your email <strong>{trackingEmail}</strong> to track your application status on the home page.
            </p>
          </div>
        )}

        {/* Status Info */}
        <div className="bg-gray-50 rounded-lg p-6 mb-8">
          <h3 className="font-semibold mb-3">What happens next?</h3>
          <ol className="list-decimal list-inside space-y-2 text-sm text-gray-700">
            <li>Your payment will be verified by the Accounts Department.</li>
            <li>Once payment is approved, your documents will be forwarded to the Examination Department.</li>
            <li>The Examination Department will verify your educational credentials.</li>
            <li>You will receive the verification report at your email once completed.</li>
          </ol>
        </div>

        <div className="flex justify-center gap-4">
          <button
            onClick={() => navigate("/")}
            className="bg-primary text-white px-8 py-3 rounded font-medium hover:opacity-90"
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
