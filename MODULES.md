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

## 4. Payment Module (GrayQuest Integration)

### Payment Flow
1. User submits verification form
2. System calculates fee from fee_rules table
3. Backend creates GrayQuest payment order via API
4. User is redirected to GrayQuest hosted payment page
5. After payment, GrayQuest redirects user back to success/failure page
6. GrayQuest sends webhook (server-to-server) for authoritative status update
7. Backend polls GrayQuest Status API as fallback if webhook is missed
8. On success: status -> "Payment Approved", tracking email with invoice sent

### Payment Endpoints
- `POST /initiate-public`: Anonymous student payment initiation
- `POST /initiate`: Authenticated agency payment initiation
- `GET /verify-status`: Frontend status check after redirect (by reference ID + verification ID)
- `GET /resolve-gq`: Resolve payment by GrayQuest application code
- `GET /check-status/{id}`: Fallback GQ sync (authenticated)
- `GET /history/{id}`: Payment attempt history (authenticated)
- `POST /webhook`: GrayQuest webhook receiver (IP-whitelisted)

### Payment Data
- Amount, GQ reference ID, application code, order code, payment method
- Bank reference ID, transaction ID
- Invoice number (auto-generated: NMIMS-INV-YYYYMM-NNNN)
- Payment status: pending, completed, failed
- Linked to verification request

### Security
- `check-status` and `history` endpoints require JWT authentication
- Webhook endpoint secured via IP whitelist
- No enumeration of all pending payments (scoped queries only)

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
- List all registered agencies with status and verification request stats
- Approve: Activates agency account, agency can now login
- Reject: Requires remarks, agency remains inactive
- Delete (Super Admin only): Permanently removes agency and all their requests, with confirmation dialog

### Admin User Management (`/admin/dashboard`)
- Create new admin accounts (Super Admin only)
- Delete admin accounts (Super Admin only, cannot delete self or last super admin), with confirmation dialog
- Role assignment: admin or super_admin

### Analytics Dashboard (`/admin/dashboard`)
- KPI cards: total requests, pending, completed, revenue
- Charts with date range filters
- Verification request statistics per agency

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
- Generated server-side with sequential numbering (NMIMS-INV-YYYYMM-NNNN)
- PDF generated via ReportLab with NMIMS branding
- Contains: Application details, fee breakdown, payment info, GST
- Downloadable from user dashboard and via tracking page

---

## 7. Email Notification Module

### Notifications Sent
- **Approval Email**: Sent to applicant when verification is approved
- **Rejection Email**: Sent with reason and link to re-upload documents
- **Forward Email**: Sent to reviewers when admin forwards for review
- **Tracking Email**: Sent after successful payment with tracking number and invoice link
- **Password Reset Email**: Sent with secure reset link (token-based)
- **Registration Email**: Confirmation on signup/agency registration

### Implementation
- SMTP integration via environment variables (Gmail App Passwords supported)
- When `SMTP_ENABLED=false`, emails are printed to server console for development
- When `SMTP_ENABLED=true`, real emails sent via configured SMTP server
- Email templates include applicant name, request details, action links, tracking info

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
- Served via authenticated download endpoint (JWT via header or `?token=` query param, or tracking credentials for public tracking flow)
