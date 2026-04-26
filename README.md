# SwaggerLens — AI-Powered API Documentation Generator

> **Hackathon**: WeMakeDevs × OpenMetadata — *Fixing the Timeline of Data*

[![OpenMetadata](https://img.shields.io/badge/OpenMetadata-1.12.6-blue)](https://open-metadata.org/)
[![Gemini](https://img.shields.io/badge/Gemini-2.5_Flash-purple)](https://ai.google.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com/)

## 🔍 Problem

In today's API-driven world, REST API documentation is often **missing, outdated, or incomplete**. Manual Swagger/OpenAPI documentation is tedious and error-prone. Undocumented APIs become "shadow APIs" — security risks and productivity killers.

## 💡 Solution

**SwaggerLens** automatically generates complete OpenAPI/Swagger documentation by analyzing application logs using AI, then publishes it directly into **OpenMetadata** for centralized API governance, discovery, and management.

```
Application Logs  ──→  Log Parser  ──→  Gemini AI  ──→  OpenAPI Spec  ──→  OpenMetadata
  (Nginx/JSON/etc)     (Endpoint       (Schema         (Validated       (API Service,
                        Discovery)      Inference)      & Hosted)        Collections,
                                                                         Endpoints)
```

## ✨ Features

- **🔍 Multi-Format Log Parsing** — Nginx, Apache, Spring Boot, Express, JSON structured logs
- **🧠 AI-Powered Generation** — Google Gemini generates complete OpenAPI 3.0 specs with schemas, descriptions, and examples
- **🔄 Smart Path Normalization** — Converts `/users/123` → `/users/{userId}` with context-aware parameter naming
- **✅ Auto-Validation & Repair** — Validates generated specs and auto-fixes common issues
- **🏛️ Deep OpenMetadata Integration** — Creates API Services, Collections, and Endpoints directly in OpenMetadata
- **📊 Premium Dashboard** — Dark glassmorphism UI with live streaming generation and Swagger UI preview
- **🗄️ Elasticsearch Support** — Read logs directly from your ES instance

## 🏗️ Architecture

| Layer | Component | Technology |
|-------|-----------|-----------|
| **Log Storage** | Application logs | Elasticsearch / File upload |
| **Backend** | API + Pipeline | Python · FastAPI |
| **AI Engine** | Doc generation | Google Gemini 2.5 Flash |
| **Spec Output** | Standard format | OpenAPI 3.0.3 |
| **Governance** | Metadata catalog | OpenMetadata 1.12.6 |
| **Frontend** | Dashboard | HTML · CSS · JavaScript |

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- [uv](https://github.com/astral-sh/uv) or pip
- Google Gemini API key
- OpenMetadata running (optional, for push feature)

### Setup

```bash
# Clone the repo
cd /path/to/APIDocumentation

# Create virtual environment & install deps
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY

# Run the app
python -m uvicorn app.main:app --reload --port 8010
```

Open **http://localhost:8010** in your browser.

### Demo Flow

1. **Select a log source** — Upload a file, paste text, or pick a sample
2. **Parse & discover** — Click "Parse & Discover Endpoints" to extract API patterns
3. **Generate Swagger** — Click "Generate Swagger with AI" for Gemini-powered docs
4. **Preview** — View the spec in Swagger UI or download YAML/JSON
5. **Publish** — Push to OpenMetadata with one click

## 📂 Project Structure

```
APIDocumentation/
├── app/
│   ├── main.py              # FastAPI routes
│   ├── config.py             # Configuration
│   ├── log_parser.py         # Multi-format log parser
│   ├── path_normalizer.py    # URL path normalization
│   ├── es_reader.py          # Elasticsearch reader
│   ├── llm_generator.py      # Gemini-powered OpenAPI generator
│   ├── spec_validator.py     # OpenAPI validation & repair
│   ├── openmetadata_client.py # OpenMetadata integration
│   └── models.py             # Pydantic models
├── static/                   # Frontend dashboard
├── sample_logs/              # Demo log files
├── generated_specs/          # Output specs
└── requirements.txt
```

## 🏛️ OpenMetadata Integration

SwaggerLens deeply integrates with OpenMetadata:

1. **API Service Creation** — Registers a REST API service entity
2. **API Collections** — Groups endpoints by resource/tag
3. **API Endpoints** — Creates individual endpoint entities with methods, URLs, and descriptions
4. **Health Monitoring** — Real-time connection status in the dashboard

## 📝 Supported Log Formats

| Format | Detection | Example |
|--------|-----------|---------|
| Nginx/Apache | Auto | `192.168.1.1 - - [date] "GET /api/users HTTP/1.1" 200 4523` |
| Spring Boot | Auto | `2026-04-26 10:15 INFO : GET /api/users 200 in 45ms` |
| JSON Structured | Auto | `{"method":"GET","path":"/api/users","status":200}` |
| Express/Morgan | Auto | Same as Nginx combined format |

## 🏆 Hackathon Alignment

| Criteria | How SwaggerLens Delivers |
|----------|--------------------------|
| **Impact** | Solves undocumented/shadow API problem |
| **Innovation** | Novel AI + logs → auto-generated API docs |
| **Technical Excellence** | End-to-end: ES → AI → OpenAPI → OpenMetadata |
| **Best Use of OpenMetadata** | Deep: Services, Collections, Endpoints |
| **User Experience** | Premium dark dashboard with live generation |
| **Presentation** | Clear 5-step pipeline demo |

## 📄 License

MIT
