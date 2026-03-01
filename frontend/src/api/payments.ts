import api from "./client";

export const paymentApi = {
  initiate: (data: { verificationId: string; paymentMethod: string }) =>
    api.post("/payments/initiate", {
      verification_id: data.verificationId,
      payment_method: data.paymentMethod,
    }),

  /** Public payment initiate for anonymous (student) submissions. */
  initiatePublic: (data: { verificationId: string; paymentMethod: string }) =>
    api.post("/payments/initiate-public", {
      verification_id: data.verificationId,
      payment_method: data.paymentMethod,
    }),

  callback: (data: {
    verificationId: string;
    transactionId: string;
    status: string;
    bankDetails?: string;
  }) =>
    api.post("/payments/callback", {
      verification_id: data.verificationId,
      transaction_id: data.transactionId,
      status: data.status,
      bank_details: data.bankDetails || "Payment Gateway",
    }),

  /** Public payment callback for anonymous (student) submissions. */
  callbackPublic: (data: {
    verificationId: string;
    transactionId: string;
    status: string;
    bankDetails?: string;
  }) =>
    api.post("/payments/callback-public", {
      verification_id: data.verificationId,
      transaction_id: data.transactionId,
      status: data.status,
      bank_details: data.bankDetails || "Payment Gateway",
    }),

  getByVerificationId: (verificationId: string) =>
    api.get(`/payments/${verificationId}`),
};
