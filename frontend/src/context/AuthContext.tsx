import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { authApi } from "@/api/auth";

/**
 * The signed-in session, as the browser knows it.
 *
 * Deliberately minimal: the server returns only what screens actually read,
 * so no name, email, phone or account id is held here. Screens that need
 * profile data (the agency Profile tab) fetch it on demand.
 *
 * None of these fields is a security control — the server enforces every
 * permission independently. They only decide what the UI renders.
 */
interface User {
  userType: "student" | "agency" | "admin";
  /** Admins only — selects which admin screens are shown. */
  role?: string;
  /** Agencies only — shown as the dashboard title. */
  companyName?: string;
  /** Agencies only — true when a super admin has granted a fee exemption. */
  feeExempt?: boolean;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  adminLogin: (username: string, password: string) => Promise<void>;
  agencyLogin: (email: string, password: string) => Promise<void>;
  signup: (data: {
    firstName: string;
    lastName: string;
    email: string;
    phone: string;
    password: string;
  }) => Promise<void>;
  agencyRegister: (data: any) => Promise<any>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const setAuth = useCallback((userData: User) => {
    // The session lives in the httpOnly cookie the server sets on login/signup.
    // No token is stored client-side, and the server no longer returns one in
    // the response body, so there is nothing JS-readable to capture.
    setUser(userData);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // ignore network errors on logout
    }
    setUser(null);
  }, []);

  // On mount, call /me — the auth_token cookie authenticates it automatically.
  useEffect(() => {
    authApi
      .getMe()
      .then((res) => {
        setUser({
          userType: res.userType,
          role: res.role,
          companyName: res.companyName,
          feeExempt: res.feeExempt,
        });
      })
      .catch(() => {
        // 401 = no valid session — stay logged out, don't crash
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    await authApi.login({ email, password });
    setAuth({ userType: "student" });
  };

  const adminLogin = async (username: string, password: string) => {
    const res = await authApi.adminLogin({ username, password });
    setAuth({ userType: "admin", role: res.user.role });
  };

  const agencyLogin = async (email: string, password: string) => {
    const res = await authApi.agencyLogin({ email, password });
    setAuth({
      userType: "agency",
      companyName: res.user.companyName,
      feeExempt: res.user.feeExempt,
    });
  };

  const signup = async (data: {
    firstName: string;
    lastName: string;
    email: string;
    phone: string;
    password: string;
  }) => {
    await authApi.signup(data);
    setAuth({ userType: "student" });
  };

  const agencyRegister = async (data: any) => {
    return await authApi.agencyRegister(data);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        adminLogin,
        agencyLogin,
        signup,
        agencyRegister,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}

export default AuthContext;
