# Third-Party Agency Registration - Test Data & Debugging Guide

## Why 422 Error Occurs

The 422 **Unprocessable Entity** error means the request body doesn't match the expected schema. Here are the **REQUIRED fields**:

### Required Fields (Must Always Be Provided):
1. `legal_name` - String, min 1 char, max 300 chars
2. `contact_first_name` - String, min 1 char, max 100 chars
3. `contact_last_name` - String, min 1 char, max 100 chars
4. `contact_email` - Valid email format (EmailStr)
5. `contact_mobile` - String, min 10 digits, max 20 chars
6. `password` - String, min 6 characters

### Optional Fields (Can Be Null/Omitted):
- `agency_type`
- `year_of_establishment`
- `registration_license_number`
- `country_of_registration` (defaults to "India")
- `registered_address`
- `operational_address`
- `website_url`
- `gst_number`
- `pan_number`
- `contact_designation`
- `contact_alternate_phone`

---

## Test Data Sets

### ✅ VALID - Minimal Registration (Required Fields Only)
```json
{
  "legal_name": "ABC Verification Services",
  "contact_first_name": "Rajesh",
  "contact_last_name": "Kumar",
  "contact_email": "rajesh.kumar@abcverify.com",
  "contact_mobile": "9876543210",
  "password": "SecurePass123!"
}
```

### ✅ VALID - Complete Registration (All Fields)
```json
{
  "legal_name": "Global Education Verification Ltd.",
  "agency_type": "Educational Verification Agency",
  "year_of_establishment": 2015,
  "registration_license_number": "LIC/2023/45678",
  "country_of_registration": "India",
  "registered_address": "123 Business Park, Mumbai, Maharashtra 400001",
  "operational_address": "456 Tech Hub, Bangalore, Karnataka 560001",
  "website_url": "https://www.gevedu.com",
  "gst_number": "27AABCT1234A1Z5",
  "pan_number": "AAAPA1234K",
  "contact_first_name": "Priya",
  "contact_last_name": "Sharma",
  "contact_designation": "Chief Operating Officer",
  "contact_email": "priya.sharma@gevedu.com",
  "contact_mobile": "8765432109",
  "contact_alternate_phone": "9123456789",
  "password": "GlobalPass@2024"
}
```

### ✅ VALID - Agency #3
```json
{
  "legal_name": "International Credentials Verification",
  "agency_type": "International Verification",
  "year_of_establishment": 2010,
  "registration_license_number": "INT/2022/98765",
  "country_of_registration": "India",
  "registered_address": "789 International Plaza, New Delhi, Delhi 110001",
  "operational_address": "321 Global Center, Hyderabad, Telangana 500001",
  "website_url": "https://www.icverify.org",
  "gst_number": "07AABCT5678B2Z9",
  "pan_number": "BBAPB5678M",
  "contact_first_name": "Vikram",
  "contact_last_name": "Patel",
  "contact_designation": "Director",
  "contact_email": "vikram.patel@icverify.org",
  "contact_mobile": "9234567890",
  "contact_alternate_phone": "8567890123",
  "password": "VikramPass@2024"
}
```

### ✅ VALID - Agency #4
```json
{
  "legal_name": "Quick Document Verification Services",
  "agency_type": "Express Verification",
  "year_of_establishment": 2018,
  "registration_license_number": "QDV/2023/12345",
  "country_of_registration": "India",
  "registered_address": "567 Express Tower, Pune, Maharashtra 411001",
  "operational_address": "890 Speed Plaza, Chennai, Tamil Nadu 600001",
  "website_url": "https://www.quickdocverify.in",
  "gst_number": "27AABCT9999C3Z1",
  "pan_number": "CCAPC9999P",
  "contact_first_name": "Sneha",
  "contact_last_name": "Singh",
  "contact_designation": "Manager - Operations",
  "contact_email": "sneha.singh@quickdocverify.in",
  "contact_mobile": "7890123456",
  "contact_alternate_phone": "9876543219",
  "password": "SnehaPass@2024"
}
```

### ❌ INVALID - Missing Required Fields
```json
{
  "legal_name": "Test Agency",
  "contact_first_name": "John"
  // Missing: contact_last_name, contact_email, contact_mobile, password
}
```
**Result:** 422 Error - Missing required fields

### ❌ INVALID - Invalid Email Format
```json
{
  "legal_name": "Test Agency",
  "contact_first_name": "John",
  "contact_last_name": "Doe",
  "contact_email": "not-a-valid-email",  // Invalid format
  "contact_mobile": "9876543210",
  "password": "Pass123"
}
```
**Result:** 422 Error - Invalid email format

### ❌ INVALID - Mobile Number Too Short
```json
{
  "legal_name": "Test Agency",
  "contact_first_name": "John",
  "contact_last_name": "Doe",
  "contact_email": "john@example.com",
  "contact_mobile": "9876",  // Must be 10-20 chars
  "password": "Pass123"
}
```
**Result:** 422 Error - Mobile number validation failed

### ❌ INVALID - Password Too Short
```json
{
  "legal_name": "Test Agency",
  "contact_first_name": "John",
  "contact_last_name": "Doe",
  "contact_email": "john@example.com",
  "contact_mobile": "9876543210",
  "password": "Pass"  // Must be at least 6 characters
}
```
**Result:** 422 Error - Password too short

---

## How to Test Registration

### Using Postman/Insomnia:

1. **Set Request Type:** `POST`
2. **URL:** `http://localhost:8000/api/auth/agency/register`
3. **Headers:**
   ```
   Content-Type: application/json
   ```
4. **Body (raw JSON):**
   ```json
   {
     "legal_name": "ABC Verification Services",
     "contact_first_name": "Rajesh",
     "contact_last_name": "Kumar",
     "contact_email": "rajesh.kumar@abcverify.com",
     "contact_mobile": "9876543210",
     "password": "SecurePass123!"
   }
   ```
5. **Send** and check response

### Expected Success Response (200 OK):
```json
{
  "message": "Registration submitted. Please wait for admin approval before logging in.",
  "agency": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "legalName": "ABC Verification Services",
    "contactEmail": "rajesh.kumar@abcverify.com",
    "registrationStatus": "Pending"
  }
}
```

### Expected Error Response (400 Bad Request):
If email already exists:
```json
{
  "detail": "Email already registered"
}
```

---

## Common Issues & Solutions

### Issue #1: 422 Unprocessable Entity
**Cause:** Missing required fields or invalid data types
**Solution:** 
- Verify all required fields are present
- Check email format is valid
- Ensure mobile number is 10-20 digits
- Ensure password is at least 6 characters

### Issue #2: 400 Bad Request - Email Already Registered
**Cause:** The email address already exists in the database
**Solution:** Use a different email address

### Issue #3: Frontend Not Sending Data Correctly
**Check:** Ensure the form in frontend is sending data with correct field names:
- `legal_name` (not `legalName`)
- `contact_first_name` (not `contactFirstName`)
- `contact_last_name` (not `contactLastName`)
- `contact_email` (not `contactEmail`)
- `contact_mobile` (not `contactMobile`)
- `contact_designation` (not `contactDesignation`)
- `contact_alternate_phone` (not `contactAlternatePhone`)

---

## Quick Copy-Paste Test Commands

### Using cURL:
```bash
curl -X POST http://localhost:8000/api/auth/agency/register \
  -H "Content-Type: application/json" \
  -d '{
    "legal_name": "ABC Verification Services",
    "contact_first_name": "Rajesh",
    "contact_last_name": "Kumar",
    "contact_email": "rajesh.kumar@abcverify.com",
    "contact_mobile": "9876543210",
    "password": "SecurePass123!"
  }'
```

### Using Python (requests):
```python
import requests

data = {
    "legal_name": "ABC Verification Services",
    "contact_first_name": "Rajesh",
    "contact_last_name": "Kumar",
    "contact_email": "rajesh.kumar@abcverify.com",
    "contact_mobile": "9876543210",
    "password": "SecurePass123!"
}

response = requests.post(
    "http://localhost:8000/api/auth/agency/register",
    json=data
)

print(response.status_code)
print(response.json())
```

### Using JavaScript (fetch):
```javascript
const data = {
  legal_name: "ABC Verification Services",
  contact_first_name: "Rajesh",
  contact_last_name: "Kumar",
  contact_email: "rajesh.kumar@abcverify.com",
  contact_mobile: "9876543210",
  password: "SecurePass123!"
};

fetch("http://localhost:8000/api/auth/agency/register", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data)
})
  .then(res => res.json())
  .then(data => console.log(data))
  .catch(err => console.error(err));
```

---

## Checklist for Successful Registration

- ✅ All **required** fields are present
- ✅ Email format is valid (contains @ and domain)
- ✅ Mobile number is 10-20 characters
- ✅ Password is at least 6 characters
- ✅ Email doesn't already exist in database
- ✅ Field names match backend schema (snake_case, not camelCase)
- ✅ Content-Type header is `application/json`
- ✅ Backend service is running on `http://localhost:8000`

---

**Status:** Ready for testing
**Last Updated:** March 2024
