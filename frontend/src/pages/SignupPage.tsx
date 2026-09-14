import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { toast } from "@/hooks/use-toast";
import { useAuth } from "@/context/AuthContext";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const SignupPage = () => {
  const navigate = useNavigate();
  const { signup } = useAuth();
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState({
    firstName: "", lastName: "", email: "", phone: "",
    password: "", confirmPassword: "", agreeTerms: false,
  });

  const handleInputChange = (field: string, value: string | boolean) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (formData.password !== formData.confirmPassword) {
      toast({ title: "Error", description: "Passwords do not match", variant: "destructive" });
      return;
    }
    if (!formData.agreeTerms) {
      toast({ title: "Error", description: "Please agree to Terms & Conditions", variant: "destructive" });
      return;
    }
    setLoading(true);
    try {
      await signup({
        firstName: formData.firstName, lastName: formData.lastName,
        email: formData.email, phone: formData.phone, password: formData.password,
      });
      toast({ title: "Account Created", description: "Your account has been created. Welcome!" });
      navigate("/user-dashboard");
    } catch (err: any) {
      toast({ title: "Signup Failed", description: err.message || "Could not create account", variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 max-w-2xl mx-auto w-full px-6 py-8">
        <h2 className="page-title">Create an Account</h2>
        <form onSubmit={handleSubmit} className="form-section">
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="form-label">First Name *</label>
              <input type="text" className="form-input" value={formData.firstName} onChange={(e) => handleInputChange("firstName", e.target.value)} required />
            </div>
            <div>
              <label className="form-label">Last Name *</label>
              <input type="text" className="form-input" value={formData.lastName} onChange={(e) => handleInputChange("lastName", e.target.value)} required />
            </div>
            <div className="md:col-span-2">
              <label className="form-label">Email *</label>
              <input type="email" className="form-input" value={formData.email} onChange={(e) => handleInputChange("email", e.target.value)} required />
            </div>
            <div>
              <label className="form-label">Phone</label>
              <input type="tel" className="form-input" value={formData.phone} onChange={(e) => handleInputChange("phone", e.target.value)} />
            </div>
            <div>
              <label className="form-label">Password *</label>
              <input type="password" className="form-input" value={formData.password} onChange={(e) => handleInputChange("password", e.target.value)} required />
            </div>
            <div>
              <label className="form-label">Confirm Password *</label>
              <input type="password" className="form-input" value={formData.confirmPassword} onChange={(e) => handleInputChange("confirmPassword", e.target.value)} required />
            </div>
          </div>
          <div className="mt-4">
            <div className="flex items-center gap-2">
              <input id="agreeTerms" type="checkbox" className="cursor-pointer" checked={formData.agreeTerms} onChange={(e) => handleInputChange("agreeTerms", e.target.checked)} />
              <label htmlFor="agreeTerms" className="text-sm cursor-pointer">I agree to the</label>
              <Link to="/terms" target="_blank" rel="noopener noreferrer" className="text-sm text-primary underline hover:no-underline">Terms &amp; Conditions</Link>
            </div>
          </div>
          <div className="mt-6 flex gap-4">
            <button type="submit" className="btn-primary" disabled={loading}>
              {loading ? "Creating..." : "Create Account"}
            </button>
            <Link to="/" className="btn-secondary">Back to Home</Link>
          </div>
        </form>
      </main>
      <PortalFooter />
    </div>
  );
};

export default SignupPage;
