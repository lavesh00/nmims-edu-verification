import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { paymentApi } from "@/api/payments";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const PaymentSuccessPage = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  // Our params (if GQ preserved them — usually not)
  const ref = searchParams.get("ref") || "";
  const vid = searchParams.get("vid") || "";

  // GQ redirect params (GQ overwrites query string with its own params)
  const mihpayid = searchParams.get("mihpayid") || "";
  const gqStatus = searchParams.get("status") || "";

  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const storedEmail = sessionStorage.getItem("trackingEmail") || "";

  useEffect(() => {
    const hasOurParams = ref && vid;
    const hasGqParams = mihpayid && gqStatus === "success";

    if (!hasOurParams && !hasGqParams) {
      setLoading(false);
      return;
    }

    const poll = async (attempts = 0) => {
      try {
        let result: any;
        if (hasOurParams) {
          // Original flow: look up by our ref + vid
          result = await paymentApi.verifyStatus(ref, vid);
        } else {
          // GQ redirect flow: look up by mihpayid (application_code)
          // Pass vid from sessionStorage so backend can scope the lookup
          const storedVid = sessionStorage.getItem("submittedRequestId") || undefined;
          result = await paymentApi.resolveGq(mihpayid, storedVid);
        }
        setStatus(result);
        if (result.paymentStatus === "completed" || result.paymentStatus === "failed" || attempts >= 6) {
          setLoading(false);
        } else {
          const delay = attempts < 2 ? 3000 : 2500;
          setTimeout(() => poll(attempts + 1), delay);
        }
      } catch {
        if (attempts >= 4) setLoading(false);
        else setTimeout(() => poll(attempts + 1), 3000);
      }
    };
    // Small initial delay to let GQ finalize
    setTimeout(() => poll(), 2000);
  }, [ref, vid, mihpayid, gqStatus]);

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col bg-background">
        <PortalHeader />
        <main className="flex-1 flex items-center justify-center flex-col gap-4">
          <div className="w-12 h-12 border-4 border-primary border-t-transparent rounded-full animate-spin" />
          <p className="text-lg font-medium">Confirming your payment...</p>
          <p className="text-sm text-muted-foreground">Please wait while we verify with the payment gateway.</p>
        </main>
        <PortalFooter />
      </div>
    );
  }

  const isConfirmed = status?.paymentStatus === "completed";

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />
      <main className="flex-1 flex items-center justify-center py-12">
        <div className="max-w-lg w-full mx-4 form-section text-center">
          {isConfirmed ? (
            <>
              <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-6">
                <span className="text-4xl">&#10003;</span>
              </div>
              <h1 className="text-2xl font-bold mb-2">Payment Successful!</h1>
              <p className="text-muted-foreground mb-6">
                Your verification fee has been received. A tracking link has been sent
                {storedEmail ? (
                  <>
                    {" "}to <strong>{storedEmail}</strong>.
                  </>
                ) : (
                  " to your registered email address."
                )}
              </p>

              <div className="bg-muted p-4 rounded mb-6 space-y-2 text-left">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Amount Paid:</span>
                  <span className="font-medium">Rs. {status.amount}/-</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Tracking Number:</span>
                  <span className="font-bold">{status.trackingNumber}</span>
                </div>
                {status.invoiceNumber && (
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Invoice:</span>
                    <span className="font-medium">{status.invoiceNumber}</span>
                  </div>
                )}
                {status.gqPaymentMethod && (
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Payment Method:</span>
                    <span className="font-medium">{status.gqPaymentMethod.toUpperCase()}</span>
                  </div>
                )}
              </div>

              <div className="note-box mb-6">
                <p className="text-sm">Check your email (including spam folder) for the tracking link.</p>
              </div>

              <div className="flex gap-3 justify-center">
                {storedEmail && (
                  <button
                    onClick={() => navigate(`/track-status?tracking=${encodeURIComponent(status.trackingNumber)}&email=${encodeURIComponent(storedEmail)}`)}
                    className="btn-primary"
                  >
                    Track Application
                  </button>
                )}
                <button onClick={() => navigate("/")} className="btn-secondary">Back to Home</button>
              </div>
            </>
          ) : (
            <>
              <div className="w-20 h-20 bg-yellow-100 rounded-full flex items-center justify-center mx-auto mb-6">
                <span className="text-4xl">&#8987;</span>
              </div>
              <h1 className="text-2xl font-bold mb-2">Payment Processing</h1>
              <p className="text-muted-foreground mb-6">
                Your payment is being processed. This may take a few minutes.
                You will receive an email with your tracking link once confirmed.
              </p>
              <div className="flex gap-3 justify-center">
                <button onClick={() => window.location.reload()} className="btn-primary">Check Again</button>
                <button onClick={() => navigate("/")} className="btn-secondary">Back to Home</button>
              </div>
            </>
          )}
        </div>
      </main>
      <PortalFooter />
    </div>
  );
};

export default PaymentSuccessPage;
