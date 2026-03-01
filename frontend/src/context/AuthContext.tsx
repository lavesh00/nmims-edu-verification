import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { authApi } from "@/api/auth";

interface User {
  id: string;
  email?: string;
  firstName?: string;
  lastName?: string;
  username?: string;
  fullName?: string;
  userType: "student" | "agency" | "admin";
  companyName?: string;
  legalName?: string;
  contactFirstName?: string;
  contactLastName?: string;
  contactEmail?: string;
  phone?: string;
  role?: string;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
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
  const [token, setToken] = useState<string | null>(
    localStorage.getItem("authToken")
  );
  const [isLoading, setIsLoading] = useState(true);

  const setAuth = useCallback((tokenValue: string, userData: any) => {
    localStorage.setItem("authToken", tokenValue);
    setToken(tokenValue);
    setUser(userData);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("authToken");
    sessionStorage.removeItem("currentUser");
    setToken(null);
    setUser(null);
  }, []);

  // Check token validity on mount
  useEffect(() => {
    const checkAuth = async () => {
      const savedToken = localStorage.getItem("authToken");
      if (!savedToken) {
        setIsLoading(false);
        return;
      }
      try {
        const res = await authApi.getMe();
        setUser({
          id: res.id,
          email: res.email || res.contactEmail,
          firstName: res.firstName || res.contactFirstName,
          lastName: res.lastName || res.contactLastName,
          username: res.username,
          fullName: res.fullName,
          userType: res.userType,
          companyName: res.companyName || res.legalName,
          legalName: res.legalName,
          contactFirstName: res.contactFirstName,
          contactLastName: res.contactLastName,
          contactEmail: res.contactEmail,
          phone: res.phone,
          role: res.role,
        });
      } catch {
        localStorage.removeItem("authToken");
        setToken(null);
      }
      setIsLoading(false);
    };
    checkAuth();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    const u = res.user;
    setAuth(res.access_token, {
      id: u.id,
      email: u.email,
      firstName: u.firstName,
      lastName: u.lastName,
      userType: u.userType || "student",
      phone: u.phone,
    });
    // Also set sessionStorage for backward compatibility
    sessionStorage.setItem(
      "currentUser",
      JSON.stringify({
        firstName: u.firstName,
        lastName: u.lastName,
        email: u.email,
        phone: u.phone,
        userType: "Student",
      })
    );
  };

  const adminLogin = async (username: string, password: string) => {
    const res = await authApi.adminLogin({ username, password });
    const u = res.user;
    setAuth(res.access_token, {
      id: u.id,
      username: u.username,
      fullName: u.fullName,
      email: u.email,
      userType: "admin",
      role: u.role,
    });
    sessionStorage.setItem(
      "currentUser",
      JSON.stringify({
        firstName: u.fullName || u.username,
        lastName: "",
        email: u.email,
        userType: "Admin",
      })
    );
  };

  const agencyLogin = async (email: string, password: string) => {
    const res = await authApi.agencyLogin({ email, password });
    const u = res.user;
    setAuth(res.access_token, {
      id: u.id,
      email: u.contactEmail,
      contactFirstName: u.contactFirstName,
      contactLastName: u.contactLastName,
      contactEmail: u.contactEmail,
      companyName: u.companyName || u.legalName,
      legalName: u.legalName,
      userType: "agency",
    });
    sessionStorage.setItem(
      "currentUser",
      JSON.stringify({
        firstName: u.contactFirstName,
        lastName: u.contactLastName,
        email: u.contactEmail,
        companyName: u.companyName,
        userType: "Third Party",
      })
    );
  };

  const signup = async (data: {
    firstName: string;
    lastName: string;
    email: string;
    phone: string;
    password: string;
  }) => {
    const res = await authApi.signup(data);
    const u = res.user;
    setAuth(res.access_token, {
      id: u.id,
      email: u.email,
      firstName: u.firstName,
      lastName: u.lastName,
      userType: "student",
      phone: u.phone,
    });
    sessionStorage.setItem(
      "currentUser",
      JSON.stringify({
        firstName: u.firstName,
        lastName: u.lastName,
        email: u.email,
        phone: u.phone,
        userType: "Student",
      })
    );
  };

  const agencyRegister = async (data: any) => {
    return await authApi.agencyRegister(data);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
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
