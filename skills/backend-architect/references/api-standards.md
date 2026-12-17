# Backend API & Error Standards Reference

## Standard Error Envelope
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields failed validation.",
    "field_errors": [
      { "field": "email", "reason": "must be a valid email address" }
    ],
    "request_id": "req_01JABC123"
  }
}
```

## HTTP Status Mapping
- `200 OK`: Successful read or idempotent update.
- `201 Created`: Resource created (include `Location` header or created object).
- `204 No Content`: Successful delete or state transition with no payload.
- `400 Bad Request`: Malformed syntax / invalid request structure.
- `401 Unauthorized`: Missing or invalid credentials.
- `403 Forbidden`: Authenticated, but lacks permission for this resource/action.
- `404 Not Found`: Resource does not exist (or hidden for authorization privacy).
- `409 Conflict`: Unique constraint collision or optimistic-lock version mismatch.
- `422 Unprocessable Entity`: Structurally valid payload failing business/schema validation.
- `429 Too Many Requests`: Rate limit exceeded (include `Retry-After` header).
- `500 / 503`: Unhandled internal failure / upstream unavailable (never leak internals).
