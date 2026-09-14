import { Link } from "react-router-dom";
import PortalHeader from "@/components/PortalHeader";
import PortalFooter from "@/components/PortalFooter";

const LAST_UPDATED = "14 September 2026";

interface Section {
  id: string;
  title: string;
  body: React.ReactNode;
}

const sections: Section[] = [
  {
    id: "about",
    title: "About this portal",
    body: (
      <p>
        The Education Verification Portal of SVKM’s NMIMS (Deemed-to-be University) (“the University”,
        “we”) lets students and alumni request verification of their own academic records, and lets
        registered third-party organisations — employers, background verification companies, recruitment
        agencies, government bodies and similar — request verification of a candidate’s records.
      </p>
    ),
  },
  {
    id: "acceptance",
    title: "Accepting these terms",
    body: (
      <>
        <p>
          By registering, submitting a verification request or otherwise using the portal, you agree to
          these Terms &amp; Conditions. If you do not agree, please do not use the portal.
        </p>
        <p>
          If you use the portal on behalf of an organisation, you confirm that you are authorised to act
          for that organisation and to accept these terms on its behalf.
        </p>
      </>
    ),
  },
  {
    id: "eligibility",
    title: "Who may use the portal",
    body: (
      <ul>
        <li>Students and alumni may request verification of their own academic records only.</li>
        <li>
          Third-party organisations must register an account. An account can be used only after the
          University has reviewed and approved the registration.
        </li>
        <li>
          The University may refuse a registration, and may suspend or deactivate any account that breaches
          these terms or is used improperly.
        </li>
      </ul>
    ),
  },
  {
    id: "consent",
    title: "Candidate consent (third-party organisations)",
    body: (
      <>
        <p>
          Before requesting verification of a candidate’s records, you must have the candidate’s informed
          consent and any authorisation required by law for the purpose of the verification.
        </p>
        <p>
          The University may ask for evidence of that consent at any time, and may decline or withhold a
          request where it is not provided.
        </p>
      </>
    ),
  },
  {
    id: "information",
    title: "Accuracy of information and documents",
    body: (
      <>
        <p>
          You must provide information that is true, complete and current, and upload only genuine copies of
          documents issued by the University. Documents must be in PDF, JPG or PNG format, up to 10 MB each.
        </p>
        <p>
          Requests containing false information or forged, altered or unrelated documents will be rejected.
          The University may retain such material and report the matter to the appropriate authorities.
        </p>
      </>
    ),
  },
  {
    id: "fees",
    title: "Fees and payment",
    body: (
      <ul>
        <li>
          The fee for a request is shown before you pay. It depends on the year of passing and on the
          processing option you choose (Regular or Urgent), and includes applicable taxes such as GST.
        </li>
        <li>
          Payments are made online through the University’s payment gateway partner. A request is taken up
          for verification only after the payment has been confirmed.
        </li>
        <li>
          The fee is for processing the request and does not depend on the outcome of the verification.
          Refunds, where applicable, are handled under the University’s refund policy.
        </li>
        <li>
          Fee exemptions for eligible organisations are granted only by the University, at its discretion.
        </li>
      </ul>
    ),
  },
  {
    id: "processing",
    title: "Processing and outcome",
    body: (
      <ul>
        <li>
          Requests are verified against the University’s official records. Processing times are indicative;
          Urgent requests are prioritised but a completion date is not guaranteed.
        </li>
        <li>
          A request may be reviewed by the University’s departments or forwarded to authorised reviewers
          within the University.
        </li>
        <li>
          The outcome — a verification letter, or a letter explaining why the request could not be
          verified — is sent to the email address given in the request.
        </li>
        <li>
          A verification confirms only what the University’s records show at the time it is issued. The
          University’s records are final.
        </li>
      </ul>
    ),
  },
  {
    id: "resubmission",
    title: "Rejected requests and resubmission",
    body: (
      <ul>
        <li>
          If a request is rejected, the applicant may correct the details and resubmit it using the link
          provided, up to three times.
        </li>
        <li>A resubmission corrects the same request. It cannot be used to verify a different candidate.</li>
        <li>
          If a correction changes the applicable fee, the difference must be paid before the request is
          processed.
        </li>
      </ul>
    ),
  },
  {
    id: "tracking",
    title: "Tracking a request",
    body: (
      <p>
        Every request receives a tracking number. Anyone with the tracking number and the email address used
        for the request can view its status, so keep both confidential.
      </p>
    ),
  },
  {
    id: "accounts",
    title: "Accounts and security",
    body: (
      <ul>
        <li>
          You are responsible for keeping your password confidential and for all activity under your account.
        </li>
        <li>
          For your protection, sessions expire after a period of time and password reset links are valid for
          one hour.
        </li>
        <li>Tell the University promptly if you suspect unauthorised use of your account.</li>
      </ul>
    ),
  },
  {
    id: "acceptable-use",
    title: "Acceptable use",
    body: (
      <>
        <p>You must not:</p>
        <ul>
          <li>try to access requests, documents or accounts that are not yours;</li>
          <li>interfere with, overload or attempt to bypass the security of the portal;</li>
          <li>use automated tools to collect data from the portal; or</li>
          <li>use the portal for any unlawful, fraudulent or misleading purpose.</li>
        </ul>
      </>
    ),
  },
  {
    id: "privacy",
    title: "Privacy and data protection",
    body: (
      <>
        <p>
          We collect the details needed to process a request — such as names, student number, programme,
          year of passing, contact details, uploaded documents and payment references — and use them only to
          verify records, communicate about the request, account for fees and meet legal obligations.
        </p>
        <p>
          This information is shared only with University staff involved in the verification, with our
          payment gateway partner for the payment, and with the requesting party to the extent needed to
          deliver the outcome. It is handled in accordance with applicable Indian law, including the Digital
          Personal Data Protection Act, 2023, and retained for as long as these purposes and audit
          requirements need.
        </p>
      </>
    ),
  },
  {
    id: "results",
    title: "Use of verification results",
    body: (
      <p>
        Verification letters may be used only for the purpose for which verification was requested, such as
        employment, admission or background screening. They must not be altered, and must not be presented as
        confirming anything beyond what they state.
      </p>
    ),
  },
  {
    id: "ip",
    title: "Intellectual property",
    body: (
      <p>
        The portal, its content, and the NMIMS name and logo belong to SVKM’s NMIMS and may not be copied or
        used without the University’s written permission.
      </p>
    ),
  },
  {
    id: "liability",
    title: "Availability and limitation of liability",
    body: (
      <>
        <p>
          The portal is provided on an “as available” basis and may be unavailable at times, for example
          during maintenance.
        </p>
        <p>
          To the extent permitted by law, the University is not liable for indirect or consequential loss, or
          for delays or failures caused by incorrect information supplied by a user, or by third-party
          services such as payment gateways and email providers.
        </p>
      </>
    ),
  },
  {
    id: "changes",
    title: "Changes to these terms",
    body: (
      <p>
        The University may update these terms from time to time. The date at the top of this page shows when
        they last changed. Continuing to use the portal after a change means you accept the updated terms.
      </p>
    ),
  },
  {
    id: "law",
    title: "Governing law",
    body: <p>These terms are governed by the laws of India.</p>,
  },
  {
    id: "contact",
    title: "Questions",
    body: (
      <p>
        For questions about these terms or about a request, please contact the University through the
        official NMIMS website.
      </p>
    ),
  },
];

const TermsPage = () => {
  return (
    <div className="min-h-screen flex flex-col bg-background">
      <PortalHeader />

      <main className="flex-1 max-w-4xl mx-auto w-full px-6 py-8">
        <p className="breadcrumb">
          <Link to="/" className="hover:underline">Home</Link> &rarr; Terms &amp; Conditions
        </p>

        <h2 className="page-title">Terms &amp; Conditions</h2>
        <p className="text-sm text-muted-foreground mb-6">Last updated: {LAST_UPDATED}</p>

        <nav aria-label="Contents" className="form-section">
          <h3 className="font-semibold mb-3">Contents</h3>
          <ol className="list-decimal list-inside grid gap-1 sm:grid-cols-2 text-sm">
            {sections.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`} className="text-primary hover:underline">
                  {s.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>

        <div className="form-section">
          {sections.map((s, i) => (
            <section
              key={s.id}
              id={s.id}
              className="scroll-mt-6 py-5 first:pt-0 last:pb-0 border-b border-border last:border-b-0"
            >
              <h3 className="font-semibold text-lg mb-2">
                {i + 1}. {s.title}
              </h3>
              <div className="text-sm leading-relaxed text-foreground space-y-2 [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1">
                {s.body}
              </div>
            </section>
          ))}
        </div>
      </main>

      <PortalFooter />
    </div>
  );
};

export default TermsPage;
