import { useNavigate } from "react-router-dom";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const LandingPage = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 flex items-center justify-center py-12">
        <div className="w-full max-w-6xl grid grid-cols-1 md:grid-cols-2 gap-12 px-8">
          {/* Left — Logo */}
          <div className="flex flex-col justify-center items-center md:items-start">
            <img src="/nmims-logo1.jpeg" alt="NMIMS Logo" className="w-72 mb-6" />
          </div>

          {/* Right — CTAs */}
          <div className="flex flex-col gap-6 justify-center">
            {/* Apply for Verification */}
            <div className="form-section">
              <h2 className="text-2xl font-semibold mb-3 text-center">Education Verification</h2>
              <p className="text-sm text-muted-foreground mb-6 text-center">
                Apply for verification of your NMIMS educational documents. No account required.
              </p>
              <button
                className="w-full btn-primary py-3 text-lg"
                onClick={() => navigate("/verify-document")}
              >
                Apply for Verification
              </button>
            </div>

            {/* Track Application — info only */}
            <div className="form-section">
              <h3 className="text-lg font-semibold mb-3 text-center">Track Your Application</h3>
              <div className="note-box">
                <p className="text-sm text-muted-foreground">
                  After submitting your application and completing payment, a tracking link will be
                  sent to your registered email address. Use that link to check your application status anytime.
                </p>
              </div>
            </div>

            {/* Login options */}
            <div className="flex flex-col gap-2">
              <button
                className="w-full btn-secondary"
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
