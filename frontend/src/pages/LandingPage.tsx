import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { verificationApi } from "@/api/verificationRequests";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const LandingPage = () => {
  const navigate = useNavigate();
  const [trackingNumber, setTrackingNumber] = useState("");
  const [trackingEmail, setTrackingEmail] = useState("");
  const [trackingLoading, setTrackingLoading] = useState(false);

  const handleTrack = async () => {
    if (!trackingNumber || !trackingEmail) {
      toast({ title: "Error", description: "Please enter both tracking number and email", variant: "destructive" });
      return;
    }
    setTrackingLoading(true);
    try {
      const result = await verificationApi.track(trackingNumber, trackingEmail);
      // Store result and navigate to tracking page
      sessionStorage.setItem("trackedRequest", JSON.stringify(result));
      navigate("/track-status");
    } catch (err: any) {
      toast({ title: "Not Found", description: err.message || "No application found with that tracking number and email", variant: "destructive" });
    } finally {
      setTrackingLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 flex items-center justify-center">
        <div className="w-full max-w-6xl grid grid-cols-1 md:grid-cols-2 gap-12 px-8">
          <div className="flex flex-col justify-center items-start">
            <img src="/nmims-logo1.jpeg" alt="NMIMS Logo" className="w-80 mb-6" />
            <a href="#" className="text-primary font-semibold underline">USER MANUAL</a>
          </div>
          <div className="flex flex-col gap-6 justify-center">
            {/* Apply for Verification - Main CTA */}
            <div className="w-full max-w-md border border-primary/50 p-8">
              <h2 className="text-2xl font-semibold mb-4 text-center">Education Verification</h2>
              <p className="text-sm text-gray-600 mb-6 text-center">
                Apply for verification of your NMIMS educational documents. No account required.
              </p>
              <button
                className="w-full bg-primary text-primary-foreground py-3 font-medium text-lg"
                onClick={() => navigate("/verify-document")}
              >
                Apply for Verification
              </button>
            </div>

            {/* Track Application */}
            <div className="w-full max-w-md border border-gray-300 p-6">
              <h3 className="text-lg font-semibold mb-3 text-center">Track Your Application</h3>
              <div className="mb-3">
                <label className="block text-sm mb-1">Tracking Number</label>
                <input
                  type="text"
                  placeholder="e.g. VER-A1B2C3D4"
                  className="w-full border border-gray-300 px-3 py-2 focus:outline-none focus:border-primary"
                  value={trackingNumber}
                  onChange={(e) => setTrackingNumber(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleTrack()}
                />
              </div>
              <div className="mb-4">
                <label className="block text-sm mb-1">Email</label>
                <input
                  type="email"
                  placeholder="Email used in application"
                  className="w-full border border-gray-300 px-3 py-2 focus:outline-none focus:border-primary"
                  value={trackingEmail}
                  onChange={(e) => setTrackingEmail(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleTrack()}
                />
              </div>
              <button
                className="w-full bg-blue-500 text-white py-2 font-medium disabled:opacity-50"
                onClick={handleTrack}
                disabled={trackingLoading}
              >
                {trackingLoading ? "Searching..." : "Track Application"}
              </button>
            </div>

            {/* Other login options */}
            <div className="w-full max-w-md flex flex-col gap-2">
              <button
                className="w-full border border-primary text-primary py-2 font-medium hover:bg-primary/5"
                onClick={() => navigate("/third-party/login")}
              >
                Third Party Agency Login
              </button>
              <button
                onClick={() => navigate("/admin/login")}
                className="text-sm text-primary hover:underline text-center py-1"
              >
                University Staff / Admin Login
              </button>
            </div>
          </div>
        </div>
      </main>
      <PortalFooter />
    </div>
  );
};

export default LandingPage;
