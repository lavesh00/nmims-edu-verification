import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import ProtectedRoute from "@/components/ProtectedRoute";

// Public Pages
import Index from "./pages/Index";
import VerifyDocumentPage from "./pages/VerifyDocumentPage";
import VerificationSuccessPage from "./pages/VerificationSuccessPage";
import TrackStatusPage from "./pages/TrackStatusPage";

// Third Party Flow
import ThirdPartyLoginPage from "./pages/ThirdPartyLoginPage";
import ThirdPartyRegisterPage from "./pages/ThirdPartyRegisterPage";
import ThirdPartyDashboardPage from "./pages/ThirdPartyDashboardPage";
import ThirdPartyApplyPage from "./pages/ThirdPartyApplyPage";

// Admin Flow
import AdminLoginPage from "./pages/AdminLoginPage";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import AdminVerificationPage from "./pages/AdminVerificationPage";
import AdminReportsPage from "./pages/AdminReportsPage";

import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <AuthProvider>
      <TooltipProvider>
        <Toaster />
        <Sonner />

        <BrowserRouter>
          <Routes>
            {/* Landing - No login required */}
            <Route path="/" element={<Index />} />

            {/* Student Flow - No auth required */}
            <Route path="/verify-document" element={<VerifyDocumentPage />} />
            <Route path="/verification-success" element={<VerificationSuccessPage />} />
            <Route path="/track-status" element={<TrackStatusPage />} />

            {/* Third Party Flow - Login pages are public */}
            <Route path="/third-party/login" element={<ThirdPartyLoginPage />} />
            <Route path="/third-party/register" element={<ThirdPartyRegisterPage />} />

            {/* Third Party Flow - Protected */}
            <Route
              path="/third-party/dashboard"
              element={
                <ProtectedRoute allowedUserTypes={["agency"]} redirectTo="/third-party/login">
                  <ThirdPartyDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/third-party/apply"
              element={
                <ProtectedRoute allowedUserTypes={["agency"]} redirectTo="/third-party/login">
                  <ThirdPartyApplyPage />
                </ProtectedRoute>
              }
            />

            {/* Admin Flow - Login page is public */}
            <Route path="/admin/login" element={<AdminLoginPage />} />

            {/* Admin Flow - Protected */}
            <Route
              path="/admin/dashboard"
              element={
                <ProtectedRoute allowedUserTypes={["admin"]}>
                  <AdminDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/verification/:id"
              element={
                <ProtectedRoute allowedUserTypes={["admin"]}>
                  <AdminVerificationPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/reports"
              element={
                <ProtectedRoute allowedUserTypes={["admin"]}>
                  <AdminReportsPage />
                </ProtectedRoute>
              }
            />

            {/* Fallback */}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
    </AuthProvider>
  </QueryClientProvider>
);

export default App;
