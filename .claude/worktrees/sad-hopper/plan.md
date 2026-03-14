# NMIMS Verification Portal - Major Enhancement Plan

## Phase 1: Database & Seed Changes (Foundation)
- Add `forwarded_to_admin_id UUID` column to verification_requests
- Update fee_rules seed values to match required amounts (4720, 5900, 7080, 9440, 11800 inclusive of GST)
- Add migration queries in seed.py for existing databases

## Phase 2: Remove Payment Approval Queue (Req 4)
- Change status after successful payment from `PENDING_PAYMENT_APPROVAL` → `PAYMENT_APPROVED` (4 locations in payment_routes.py)
- Remove Payment Approval Queue UI from AdminDashboardPage
- Remove approvePayment/rejectPayment API methods and backend endpoints

## Phase 3: Agency Registration - ID Proof Upload (Req 1)
- Backend: Convert agency/register to accept multipart/form-data + UploadFile for id_proof
- Frontend: Add file input to ThirdPartyRegisterPage, send FormData
- Store id_proof in attachments table with file_category='id_proof'

## Phase 4: Admin Agency Detail View with Modify (Req 2)
- Backend: Add GET /api/admin/agencies/{id} with full details + id_proof attachment
- Backend: Add PATCH /api/admin/agencies/{id} for admin modifications
- Frontend: Agency detail modal with all fields, ID proof preview, edit capability, approve/reject

## Phase 5: Remove User Management, Add Forwarded Tab (Reqs 7, 8f)
- Remove "User Management" tab
- Add "Forwarded" tab showing requests forwarded to current admin
- Backend: Add GET /api/admin/forwarded-requests endpoint
- Change forward-for-review to use admin dropdown instead of email text field

## Phase 6: Admin Verification Page Enhancements (Reqs 5, 8e, 8f, 8g)
- Show ALL fields (school, campus, programme, stream, semester, request type, amount) (8g)
- Show payment IDs section (GQ App Code, Order Code, Reference ID, Bank Ref, Invoice #) (5)
- Change approval to require manual document upload instead of auto-generate (8e)
- Forward dropdown populated from admin users list (8f)

## Phase 7: Reports Enhancement (Req 6)
- Add payment ID columns to reports table and CSV export
- GQ Application Code, Reference ID, Bank Reference, Invoice Number

## Phase 8: Formal Invoice/Bill PDF (Req 3)
- Replace HTML invoice with formal PDF (reportlab)
- Agency requests: bill in agency name + employee name
- Individual requests: bill in individual's name
- Include GST breakdown, payment details, NMIMS branding

## Phase 9: Super Admin Master Data Management (Reqs 8b, 8c)
- Backend: CRUD endpoints for schools, campuses, programmes (super admin only)
- Backend: CRUD endpoints for fee_rules
- Frontend: New "Master Data" tab with tables for schools/campuses/programmes/fees
- Fee structure table matching the provided screenshot format

## Phase 10: Dashboard Filters (Req 8d)
- Backend: Add filter params (date range, school, SAP no, name) to verification requests endpoint
- Frontend: Filter bar above All Verification Requests table

## Files Modified (Major)
- `backend/app/db/schema.sql` + `seed.py` - schema + seed changes
- `backend/app/routes/payment_routes.py` - remove payment approval status
- `backend/app/routes/admin_routes.py` - agency detail, forwarded, reports, master CRUD
- `backend/app/routes/auth_routes.py` - multipart agency registration
- `backend/app/routes/verification_routes.py` - invoice PDF, full details
- `backend/app/routes/master_routes.py` - admin CRUD for master data
- `frontend/src/pages/AdminDashboardPage.tsx` - major restructure (remove payment queue, user tab, add forwarded, filters, master data)
- `frontend/src/pages/AdminVerificationPage.tsx` - full details, payment IDs, manual upload approval
- `frontend/src/pages/AdminReportsPage.tsx` - payment ID columns
- `frontend/src/pages/ThirdPartyRegisterPage.tsx` - ID proof upload
- `frontend/src/api/admin.ts` - new API methods
