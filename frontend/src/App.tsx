import { lazy, Suspense } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import ProtectedRoute from "@/components/ProtectedRoute";
import FlowGuard from "@/components/FlowGuard";

// The landing page is the entry route for most visits, so it stays eager —
// lazy-loading it would only add a loading flash before first paint.
import Index from "./pages/Index";

// Every other route is code-split. Previously all 15 pages were imported
// statically, so a visitor on the login screen downloaded the admin dashboard
// and the charting library too. This is a performance/payload change, not a
// security control: authorization is enforced server-side regardless of which
// chunks a browser chooses to fetch.

// Public Pages
const VerifyDocumentPage = lazy(() => import("./pages/VerifyDocumentPage"));
const VerificationSuccessPage = lazy(() => import("./pages/VerificationSuccessPage"));
const TrackStatusPage = lazy(() => import("./pages/TrackStatusPage"));
const ResubmitPage = lazy(() => import("./pages/ResubmitPage"));
const PaymentSuccessPage = lazy(() => import("./pages/PaymentSuccessPage"));
const PaymentFailurePage = lazy(() => import("./pages/PaymentFailurePage"));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage"));
const TermsPage = lazy(() => import("./pages/TermsPage"));

// Third Party Flow
const ThirdPartyLoginPage = lazy(() => import("./pages/ThirdPartyLoginPage"));
const ThirdPartyRegisterPage = lazy(() => import("./pages/ThirdPartyRegisterPage"));
const ThirdPartyDashboardPage = lazy(() => import("./pages/ThirdPartyDashboardPage"));
const ThirdPartyApplyPage = lazy(() => import("./pages/ThirdPartyApplyPage"));

// Admin Flow
const AdminLoginPage = lazy(() => import("./pages/AdminLoginPage"));
const AdminDashboardPage = lazy(() => import("./pages/AdminDashboardPage"));
const AdminVerificationPage = lazy(() => import("./pages/AdminVerificationPage"));
const AdminReportsPage = lazy(() => import("./pages/AdminReportsPage"));

const NotFound = lazy(() => import("./pages/NotFound"));

const queryClient = new QueryClient();

/** Shown while a route's chunk is being fetched. */
const RouteFallback = () => (
  <div className="min-h-screen flex items-center justify-center">
    <p className="text-muted-foreground">Loading...</p>
  </div>
);

const App = () => (
  <QueryClientProvider client={queryClient}>
    <AuthProvider>
      <TooltipProvider>
        <Toaster />
        <Sonner />

        <BrowserRouter>
          <Suspense fallback={<RouteFallback />}>
          <Routes>
            {/* Landing - No login required */}
            <Route path="/" element={<Index />} />

            {/* Student Flow - No auth required */}
            <Route path="/verify-document" element={<VerifyDocumentPage />} />
            <Route
              path="/verification-success"
              element={
                <FlowGuard requiredKeys={["trackingNumber"]}>
                  <VerificationSuccessPage />
                </FlowGuard>
              }
            />
            <Route
              path="/track-status"
              element={
                <FlowGuard
                  requiredKeys={["trackedRequest"]}
                  alternativeQueryParams={["tracking", "email"]}
                >
                  <TrackStatusPage />
                </FlowGuard>
              }
            />

            {/* Payment gateway return pages */}
            <Route path="/payment-success" element={<PaymentSuccessPage />} />
            <Route path="/payment-failure" element={<PaymentFailurePage />} />

            {/* Resubmit rejected application — no auth, accessed via email link */}
            <Route path="/resubmit" element={<ResubmitPage />} />

            {/* Reset Password - public */}
            <Route path="/reset-password" element={<ResetPasswordPage />} />

            {/* Terms & Conditions - public */}
            <Route path="/terms" element={<TermsPage />} />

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
          </Suspense>
        </BrowserRouter>
      </TooltipProvider>
    </AuthProvider>
  </QueryClientProvider>
);

export default App;
