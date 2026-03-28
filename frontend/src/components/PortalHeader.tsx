import { Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

interface PortalHeaderProps {
  showLogout?: boolean;
  userType?: string;
  onLogout?: () => void;
}

const PortalHeader = ({ showLogout, userType, onLogout }: PortalHeaderProps) => {
  const { user, isAuthenticated } = useAuth();

  // When logged in, Home goes to dashboard instead of landing page
  const homeLink = isAuthenticated && user
    ? user.userType === "admin" ? "/admin/dashboard"
    : user.userType === "agency" ? "/third-party/dashboard"
    : "/"
    : "/";
  return (
    <header className="w-full">
      {/* TOP BAR — dark like nmims.edu */}
      <div className="portal-header">
        <div className="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <img
              src="/nmims-logo.jpeg"
              alt="NMIMS University"
              className="h-14 w-auto rounded"
            />
            <div>
              <h1 className="text-lg font-bold text-white">
                SVKM's NMIMS
              </h1>
              <p className="text-sm text-gray-300">
                Deemed-to-be University
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {userType && (
              <span className="text-xs font-medium bg-white/10 text-white px-3 py-1 rounded">
                {userType}
              </span>
            )}
            <Link
              to={homeLink}
              className="text-sm text-gray-200 hover:text-white transition-colors"
            >
              Home
            </Link>
            {showLogout && (
              <button
                onClick={onLogout}
                className="text-sm text-red-300 hover:text-red-100 transition-colors"
              >
                Logout
              </button>
            )}
          </div>
        </div>
      </div>

      {/* SECONDARY BAR — NMIMS red */}
      <div className="bg-primary text-primary-foreground">
        <div className="max-w-7xl mx-auto px-6 py-2">
          <p className="text-sm font-medium text-center">
            Online Education Verification Portal
          </p>
        </div>
      </div>
    </header>
  );
};

export default PortalHeader;
