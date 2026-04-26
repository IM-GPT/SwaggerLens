# SwaggerLens API Documentation

The SwaggerLens backend exposes REST APIs for parsing logs, generating Swagger definitions, and communicating with OpenMetadata. Because all API calls are stateless (except OpenMetadata pushing which requires tokens usually managed in `.env`), you can independently trigger them using the `curl` commands below.

---

## 1. Log Parsing APIs

### POST `/api/parse/text`
Parses raw log text and extracts the distinct API endpoints automatically generalizing variables.

**Example Request:**
```bash
curl -X POST http://localhost:8010/api/parse/text \
  -F 'log_text={"method":"GET","path":"/users/123","status":200,"responseTime":45}'
```

**Example Response:**
```json
{
  "total_lines": 1,
  "parsed_lines": 1,
  "detected_format": "json",
  "endpoints": [
    {
      "method": "GET",
      "path": "/users/123",
      "normalized_path": "/users/{id}",
      "hit_count": 1,
      "status_codes": {
        "200": 1
      },
      "avg_response_time_ms": 45,
      "sample_request_bodies": [],
      "sample_response_bodies": []
    }
  ]
}
```

---

## 2. Elasticsearch APIs

### POST `/api/es/fetch`
Fetches a sample of documents directly from a connected Elasticsearch index and parses them.

**Example Request:**
```bash
curl -X POST http://localhost:8010/api/es/fetch \
  -F 'index=api-logs-*' \
  -F 'size=500'
```

---

## 3. OpenAPI Generation API

### POST `/api/generate`
Send a compiled list of endpoints to Gemini 2.5 Flash to generate a valid OpenAPI 3.0 specification.

**Example Request:**
```bash
curl -X POST http://localhost:8010/api/generate \
  -H "Content-Type: application/json" \
  -d '{
    "service_name": "ecommerce-auth-api",
    "service_description": "Auto-generated Auth API documentation",
    "base_url": "http://localhost:8080/auth",
    "endpoints": [
      {
        "method": "POST",
        "path": "/login",
        "normalized_path": "/login",
        "hit_count": 50,
        "status_codes": { "200": 45, "401": 5 }
      }
    ]
  }'
```

**Example Response:**
```json
{
  "spec_yaml": "openapi: 3.0.3\ninfo:\n  title: ...",
  "spec_json": {
    "openapi": "3.0.3",
    "info": { ... }
  },
  "is_valid": true,
  "spec_id": "a1b2c3d4",
  "spec_url": "/specs/ecommerce-auth-api_a1b2c3d4.json"
}
```

---

## 4. Spec Management APIs

### GET `/api/specs`
Lists all generated OpenAPI specifications stored by SwaggerLens that can be viewed in the UI.

**Example Request:**
```bash
curl -X GET http://localhost:8010/api/specs
```

### GET `/docs/{spec_id}`
Returns the actual web-hosted **Swagger UI** for a specific generated ID! Open this directly in your browser.

**Example Link:**
`http://localhost:8010/docs/a1b2c3d4`

---

## 5. OpenMetadata Integration APIs

### POST `/api/openmetadata/push`
Pushes a generated OpenAPI specification directly into your OpenMetadata instance, creating the Service, Collections, and individual Endpoints.

**Example Request:**
```bash
curl -X POST http://localhost:8010/api/openmetadata/push \
  -H "Content-Type: application/json" \
  -d '{
    "spec_id": "a1b2c3d4",
    "service_name": "ecommerce-auth-api",
    "description": "API automatically discovered and documented by SwaggerLens",
    "base_url": "http://localhost:8080/auth"
  }'
```

**Example Response:**
```json
{
  "service": {
    "name": "ecommerce-auth-api",
    "fqn": "ecommerce-auth-api",
    "id": "e2f07ab9-1234-5678-a000-bbc32f41b2c1"
  },
  "collections_created": 1,
  "endpoints_created": 1,
  "errors": []
}
```
