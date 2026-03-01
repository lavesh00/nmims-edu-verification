# Module Descriptions

## 1. Authentication Module

### Student Authentication
- **Signup** (`/signup`): Register with name, email, phone, password. Auto-login after registration.
- **Login** (`/`): Email + password login from landing page. Redirects to user dashboard.
- **Password Reset** (`/reset-password`): Request password reset via email.

### Agency Authentication
- **Registration** (`/third-party/register`): Full business registration including legal name, agency type, registration number, contact person details, incorporation certificate upload. Registration is pending until admin approval.
- **Login** (`/third-party/login`): Email + password login. Only works after admin approves the registration.

### Admin Authentication
- **Login** (`/admin/login`): Username + password login for university staff.

### Technical Details
- JWT tokens with 24-hour expiry
- Three token types: student, agency, admin
- Passwords hashed with bcrypt
- Token stored in localStorage, validated on app mount

---

## 2. Master Data Module

### Schools
- 24 NMIMS constituent schools (SBM, MPSTME, SPPSPTM, SOL, etc.)
- Each with a unique code and full name

### Campuses
- 8 campuses: Mumbai, Shirpur, Bangalore, Hyderabad, Navi Mumbai, Indore, Dhule, Chandigarh
- Linked to schools via junction table

### Programmes
- 400+ programmes seeded from official NMIMS course list
- Each linked to a specific school and campus
- Dynamic filtering: select school -> filter campuses -> filter programmes

### Fee Rules
- Configurable fee slabs stored in database
- Regular fees by years since graduation: 0-3yr (Rs.2000), 4-5yr (Rs.3000), 6-10yr (Rs.4000), 11+yr (Rs.5000)
- Urgent: Rs.7000 (flat)
- Government: Free
- 18% GST applied on all amounts
- Calculated server-side with client preview

---

## 3. Verification Request Module

### Student Application (`/verify-document`)
- Form fields: First name, Last name, SAP/Registration number
- Dynamic dropdowns: School, Campus, Programme (filtered from master data)
- Stream, Semester, Year of Passing (with "Pursuing" option), CGPA
- Request type: Regular or Urgent (affects fee)
- Auto-calculated fee display
- Contact number (10-digit), Email for receiving verified documents
- File uploads: Degree certificate (PDF), Marksheet (PDF)

### Third-Party Application (`/third-party/apply`)
- Same form as student but with requester_type = "third_party"
- Agency submits verification on behalf of students
- Two-step process: select record type, then fill details

### Application Tracking
- **User Dashboard** (`/user-dashboard`): Lists all submitted requests with status, dates, actions
- **Third-Party Dashboard** (`/third-party/dashboard`): Agency's submitted requests
- Status progression: Pending -> Payment Received -> Payment Approved -> In Review -> Completed/Rejected
- Download invoices and verified documents when available

---

## 4. Payment Module

### Payment Flow
1. User submits verification form
2. System calculates fee from fee_rules table
3. Payment modal appears (Razorpay simulation)
4. User clicks "Pay" -> payment initiated
5. Simulated callback marks payment as completed
6. Verification request status updates to "Payment Received"
7. Entry appears on admin dashboard for review

### Payment Data
- Amount, payment method, transaction ID, bank details
- Payment status: pending, completed, failed
- Linked to verification request

---

## 5. Admin Module

### Payment Approval Queue (`/admin/dashboard`)
- Lists requests with "Payment Received" status
- Admin can approve or reject payments
- Approval changes status to "Payment Approved"
- Rejection changes status to "Payment Rejected"

### Verification Processing (`/admin/verification/:id`)
- View submitted documents (degree certificate, marksheet)
- Three actions:
  - **Approve**: Generates HTML verification confirmation document, saves as attachment, status -> "Completed", email sent to applicant
  - **Reject**: Requires rejection reason, generates rejection document, status -> "Rejected", email sent with reason and re-upload link
  - **Forward for Review**: Send to reviewers via email, status -> "In Review"
- Upload additional verified documents

### Agency Management (`/admin/dashboard`)
- List all registered agencies with status
- Approve: Activates agency account, agency can now login
- Reject: Requires remarks, agency remains inactive

### Reports (`/admin/reports`)
- View all verification requests with filters (status, date range, school)
- Summary statistics: total pending, completed, rejected, payment received
- Export to CSV with all columns
- Columns: Date, names, SAP number, school, campus, programme, year, payment, transaction ID, status

---

## 6. Document Generation Module

### Verification Confirmation
- Generated server-side when admin approves
- HTML document with NMIMS branding
- Contains: Student details, programme info, CGPA, passing year, verification status
- Saved as attachment, downloadable by applicant

### Rejection Document
- Generated server-side when admin rejects
- Contains: Student details, rejection reason
- Saved as attachment

### Invoice
- Generated client-side (HTML/print)
- Contains: Application details, fee breakdown, payment info
- Printable from user dashboard

---

## 7. Email Notification Module

### Notifications Sent
- **Approval Email**: Sent to applicant when verification is approved
- **Rejection Email**: Sent with reason and link to re-upload documents
- **Forward Email**: Sent to reviewers when admin forwards for review
- **Registration Email**: Confirmation on signup/agency registration

### Implementation
- Currently: Console mock (logs email content)
- Production-ready: Nodemailer/SMTP integration via environment variables
- Email templates include applicant name, request details, action links

---

## 8. File Storage Module

### Upload Categories
- `degree_certificates/` - Student degree certificate PDFs
- `marksheets/` - Student marksheet PDFs
- `approved_documents/` - Admin-uploaded verified documents
- `rejection_documents/` - Auto-generated rejection documents
- `incorporation_certificates/` - Agency registration documents

### Storage Strategy
- Files saved to `backend/uploads/` directory
- UUID-based filenames to prevent collisions
- Original filename preserved in database
- MIME type and file size recorded
- Served via authenticated download endpoint
