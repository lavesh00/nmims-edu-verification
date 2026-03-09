import { Navigate, useSearchParams } from "react-router-dom";

interface FlowGuardProps {
  children: React.ReactNode;
  /** sessionStorage keys that must ALL be present to allow access */
  requiredKeys: string[];
  /** Alternative: allow access if these URL query params are ALL present */
  alternativeQueryParams?: string[];
  /** Where to redirect if guard fails (default: "/") */
  redirectTo?: string;
}

/**
 * Protects routes that should only be accessible during a specific flow.
 * e.g. /verification-success requires sessionStorage trackingNumber,
 *      /track-status requires either sessionStorage trackedRequest OR query params.
 */
const FlowGuard = ({
  children,
  requiredKeys,
  alternativeQueryParams,
  redirectTo = "/",
}: FlowGuardProps) => {
  const [searchParams] = useSearchParams();

  const sessionKeysPresent = requiredKeys.every(
    (key) => sessionStorage.getItem(key) !== null
  );

  const queryParamsPresent = alternativeQueryParams
    ? alternativeQueryParams.every((param) => searchParams.get(param) !== null)
    : false;

  if (!sessionKeysPresent && !queryParamsPresent) {
    return <Navigate to={redirectTo} replace />;
  }

  return <>{children}</>;
};

export default FlowGuard;
