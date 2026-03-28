import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { authApi } from "@/api/auth";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const ResetPasswordPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");

  // Request reset form
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [emailSent, setEmailSent] = useState(false);

  // Set new password form (when token is present)
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [resetDone, setResetDone] = useState(false);

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) {
      toast({ title: "Missing Email", description: "Please enter your email address", variant: "destructive" });
      return;
    }
    setLoading(true);
    try {
      await authApi.forgotPassword(email);
      setEmailSent(true);
      toast({ title: "Reset Email Sent", description: "If an account with that email exists, a password reset link has been sent." });
    } catch (err: any) {
      toast({ title: "Error", description: err.message || "Failed to send reset email", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPassword || !confirmPassword) {
      toast({ title: "Missing Fields", description: "Please fill in both password fields", variant: "destructive" });
      return;
    }
    if (newPassword.length < 6) {
      toast({ title: "Weak Password", description: "Password must be at least 6 characters", variant: "destructive" });
      return;
    }
    if (newPassword !== confirmPassword) {
      toast({ title: "Passwords Don't Match", description: "Please ensure both passwords are the same", variant: "destructive" });
      return;
    }
    setLoading(true);
    try {
      await authApi.resetPassword(token!, newPassword);
      setResetDone(true);
      toast({ title: "Password Reset!", description: "Your password has been updated. You can now log in." });
    } catch (err: any) {
      toast({ title: "Reset Failed", description: err.message || "Invalid or expired reset link. Please request a new one.", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  // Eye icon SVGs
  const EyeOpen = (
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
  );
  const EyeClosed = (
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
  );

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />

      <main className="flex-1 max-w-md mx-auto w-full px-6 py-12">
        {/* FLOW 1: Token present — Set new password */}
        {token ? (
          <>
            <h2 className="page-title">Set New Password</h2>
            <div className="form-section">
              {resetDone ? (
                <div className="text-center space-y-4">
                  <div className="text-4xl">✅</div>
                  <p className="font-semibold text-green-700">Password Reset Successful!</p>
                  <p className="text-sm text-muted-foreground">You can now log in with your new password.</p>
                  <div className="flex gap-3 justify-center">
                    <button onClick={() => navigate("/admin/login")} className="btn-primary">Admin Login</button>
                    <button onClick={() => navigate("/third-party/login")} className="btn-secondary">Third Party Login</button>
                  </div>
                </div>
              ) : (
                <form onSubmit={handleResetSubmit} className="space-y-4">
                  <p className="text-sm text-muted-foreground mb-4">Enter your new password below.</p>

                  <div>
                    <label className="form-label">New Password</label>
                    <div className="relative">
                      <input
                        type={showPassword ? "text" : "password"}
                        className="form-input pr-10"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        placeholder="Minimum 6 characters"
                        required
                      />
                      <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-700" onClick={() => setShowPassword(!showPassword)} tabIndex={-1}>
                        {showPassword ? EyeClosed : EyeOpen}
                      </button>
                    </div>
                  </div>

                  <div>
                    <label className="form-label">Confirm Password</label>
                    <input
                      type={showPassword ? "text" : "password"}
                      className="form-input"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      required
                    />
                  </div>

                  <button type="submit" className="w-full btn-primary" disabled={loading}>
                    {loading ? "Resetting..." : "Reset Password"}
                  </button>
                </form>
              )}
            </div>
          </>
        ) : (
          /* FLOW 2: No token — Request reset email */
          <>
            <h2 className="page-title">Forgot Password</h2>
            <div className="form-section">
              {emailSent ? (
                <div className="text-center space-y-4">
                  <div className="text-4xl">📧</div>
                  <p className="font-semibold">Check Your Email</p>
                  <p className="text-sm text-muted-foreground">
                    If an account with <strong>{email}</strong> exists, we've sent a password reset link. Please check your inbox (and spam folder).
                  </p>
                  <p className="text-xs text-muted-foreground">The link will expire in 1 hour.</p>
                  <button onClick={() => { setEmailSent(false); setEmail(""); }} className="btn-secondary text-sm">
                    Try a different email
                  </button>
                </div>
              ) : (
                <form onSubmit={handleForgotSubmit} className="space-y-4">
                  <p className="text-sm text-muted-foreground mb-4">
                    Enter your registered email address and we'll send you a link to reset your password.
                  </p>

                  <div>
                    <label className="form-label">Email Address</label>
                    <input
                      type="email"
                      className="form-input"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="Enter your email"
                      required
                    />
                  </div>

                  <button type="submit" className="w-full btn-primary" disabled={loading}>
                    {loading ? "Sending..." : "Send Reset Link"}
                  </button>

                  <div className="flex gap-3 justify-center text-sm">
                    <button type="button" onClick={() => navigate("/admin/login")} className="text-primary hover:underline">Admin Login</button>
                    <span className="text-gray-300">|</span>
                    <button type="button" onClick={() => navigate("/third-party/login")} className="text-primary hover:underline">Third Party Login</button>
                    <span className="text-gray-300">|</span>
                    <button type="button" onClick={() => navigate("/")} className="text-muted-foreground hover:underline">Home</button>
                  </div>
                </form>
              )}
            </div>
          </>
        )}
      </main>

      <PortalFooter />
    </div>
  );
};

export default ResetPasswordPage;
