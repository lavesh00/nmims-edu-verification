import { Navigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedUserTypes: ("admin" | "agency" | "student")[];
  redirectTo?: string;
}

const ProtectedRoute = ({
  children,
  allowedUserTypes,
  redirectTo,
}: ProtectedRouteProps) => {
  const { user, isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">Loading...</p>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    // Determine redirect based on allowed types
    const redirect =
      redirectTo ||
      (allowedUserTypes.includes("admin")
        ? "/admin/login"
        : allowedUserTypes.includes("agency")
          ? "/third-party/login"
          : "/");
    return <Navigate to={redirect} replace />;
  }

  if (!allowedUserTypes.includes(user.userType)) {
    // User is logged in but wrong type - redirect to their appropriate page
    if (user.userType === "admin") return <Navigate to="/admin/dashboard" replace />;
    if (user.userType === "agency") return <Navigate to="/third-party/dashboard" replace />;
    return <Navigate to="/" replace />;
  }

  return <>{children}</>;
};

export default ProtectedRoute;
