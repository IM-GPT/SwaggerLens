"""SwaggerLens — FastAPI main application.

API routes for the log-to-swagger pipeline + static file serving.
"""
from __future__ import annotations
import json
import uuid
import yaml
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html

from backend import config
from backend.models import ParseResult, GenerationRequest, GenerationResult, EndpointSummary
from backend.log_parser import LogParser
from backend.path_normalizer import PathNormalizer
from backend.es_reader import ESReader
from backend.spec_validator import validate_spec, spec_to_yaml, spec_to_json
from backend.openmetadata_client import OpenMetadataClient

# ── App setup ──────────────────────────────────────────────────────────

app = FastAPI(
    title="SwaggerLens",
    description="AI-Powered API Documentation Generator for OpenMetadata",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
_static_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

# Serve generated specs
_specs_dir = config.GENERATED_SPECS_DIR
app.mount("/specs", StaticFiles(directory=str(_specs_dir)), name="specs")

# Shared instances
_parser = LogParser()
_normalizer = PathNormalizer()
_es = ESReader()
_om = OpenMetadataClient()

# In-memory spec store (for the session)
_spec_store: dict[str, dict] = {}

# ── Root ───────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main dashboard."""
    index_path = _static_dir / "index.html"
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


# ── Log Parsing ────────────────────────────────────────────────────────

@app.post("/api/parse/text")
async def parse_text(
    log_text: str = Form(...),
    format: Optional[str] = Form(None),
):
    """Parse log text and extract API endpoints."""
    entries, detected_format = _parser.parse_text(log_text, force_format=format)
    endpoints = _normalizer.aggregate(entries)

    return ParseResult(
        total_lines=len(log_text.strip().splitlines()),
        parsed_lines=len(entries),
        detected_format=detected_format,
        endpoints=endpoints,
    )


@app.post("/api/parse/file")
async def parse_file(
    file: UploadFile = File(...),
    format: Optional[str] = Form(None),
):
    """Parse an uploaded log file and extract API endpoints."""
    content = (await file.read()).decode("utf-8", errors="replace")
    entries, detected_format = _parser.parse_text(content, force_format=format)
    endpoints = _normalizer.aggregate(entries)

    return ParseResult(
        total_lines=len(content.strip().splitlines()),
        parsed_lines=len(entries),
        detected_format=detected_format,
        endpoints=endpoints,
    )


# ── Elasticsearch ──────────────────────────────────────────────────────

@app.get("/api/es/health")
async def es_health():
    """Check Elasticsearch connectivity."""
    return await _es.health_check()


@app.get("/api/es/indices")
async def es_indices(pattern: Optional[str] = None):
    """List available Elasticsearch indices."""
    indices = await _es.list_indices(pattern)
    return {"indices": indices}


@app.post("/api/es/fetch")
async def es_fetch(
    index: str = Form(...),
    size: int = Form(500),
):
    """Fetch logs from Elasticsearch and parse them."""
    text = await _es.fetch_logs_as_text(index, size)
    if not text:
        raise HTTPException(404, "No logs found in the specified index")

    entries, detected_format = _parser.parse_text(text)
    endpoints = _normalizer.aggregate(entries)

    return ParseResult(
        total_lines=len(text.strip().splitlines()),
        parsed_lines=len(entries),
        detected_format=detected_format,
        endpoints=endpoints,
    )


# ── OpenAPI Generation ─────────────────────────────────────────────────

@app.post("/api/generate")
async def generate_spec(request: Request):
    """Generate an OpenAPI spec from endpoint summaries using Gemini LLM."""
    body = await request.json()
    gen_req = GenerationRequest(**body)

    try:
        from ai_agent.llm_generator import LLMGenerator
        generator = LLMGenerator()
    except ValueError as e:
        raise HTTPException(400, str(e))

    # Generate
    yaml_text = generator.generate(
        endpoints=gen_req.endpoints,
        service_name=gen_req.service_name,
        service_description=gen_req.service_description,
        base_url=gen_req.base_url,
    )

    # Parse and validate
    spec_dict = generator.yaml_to_json(yaml_text)
    validation = validate_spec(spec_dict)

    # Save to file
    spec_id = str(uuid.uuid4())[:8]
    spec_filename = f"{gen_req.service_name}_{spec_id}.json"
    spec_path = _specs_dir / spec_filename
    spec_path.write_text(json.dumps(validation["spec"], indent=2), encoding="utf-8")

    # Also save YAML
    yaml_path = _specs_dir / f"{gen_req.service_name}_{spec_id}.yaml"
    yaml_path.write_text(spec_to_yaml(validation["spec"]), encoding="utf-8")

    # Store in memory
    _spec_store[spec_id] = validation["spec"]

    return GenerationResult(
        spec_yaml=spec_to_yaml(validation["spec"]),
        spec_json=spec_to_json(validation["spec"]),
        is_valid=validation["valid"],
        validation_errors=validation["errors"],
        confidence_score=0.85 if validation["valid"] else 0.5,
        spec_id=spec_id,
        spec_url=f"/specs/{spec_filename}",
    )


@app.post("/api/generate/stream")
async def generate_spec_stream(request: Request):
    """Stream-generate an OpenAPI spec using Gemini LLM."""
    body = await request.json()
    gen_req = GenerationRequest(**body)

    try:
        from ai_agent.llm_generator import LLMGenerator
        generator = LLMGenerator()
    except ValueError as e:
        raise HTTPException(400, str(e))

    async def stream():
        full_yaml = ""
        async for chunk in generator.generate_stream(
            endpoints=gen_req.endpoints,
            service_name=gen_req.service_name,
            service_description=gen_req.service_description,
            base_url=gen_req.base_url,
        ):
            full_yaml += chunk
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"

        # Clean up and validate the full spec
        clean_yaml = generator._clean_yaml(full_yaml)
        spec_dict = generator.yaml_to_json(clean_yaml)
        validation = validate_spec(spec_dict)

        # Save
        spec_id = str(uuid.uuid4())[:8]
        spec_filename = f"{gen_req.service_name}_{spec_id}.json"
        spec_path = _specs_dir / spec_filename
        spec_path.write_text(json.dumps(validation["spec"], indent=2), encoding="utf-8")

        yaml_path = _specs_dir / f"{gen_req.service_name}_{spec_id}.yaml"
        yaml_path.write_text(spec_to_yaml(validation["spec"]), encoding="utf-8")

        _spec_store[spec_id] = validation["spec"]

        yield f"data: {json.dumps({'done': True, 'spec_id': spec_id, 'spec_url': f'/specs/{spec_filename}', 'is_valid': validation['valid'], 'errors': validation['errors']})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── Spec Management ───────────────────────────────────────────────────

@app.get("/docs/{spec_id}", response_class=HTMLResponse)
async def swagger_ui(spec_id: str):
    """Serve Swagger UI for a generated spec."""
    return get_swagger_ui_html(
        openapi_url=f"/api/specs/{spec_id}",
        title=f"SwaggerLens UI - {spec_id}"
    )

@app.get("/api/specs/{spec_id}")
async def get_spec(spec_id: str):
    """Get a generated spec by ID or full filename basename."""
    if spec_id in _spec_store:
        return _spec_store[spec_id]

    exact_file = _specs_dir / f"{spec_id}.json"
    if exact_file.exists():
        data = json.loads(exact_file.read_text())
        _spec_store[spec_id] = data
        return data

    # Fallback for just the short uuid
    for f in _specs_dir.glob(f"*_{spec_id}.json"):
        data = json.loads(f.read_text())
        _spec_store[spec_id] = data
        return data

    raise HTTPException(404, "Spec not found")


@app.get("/api/specs")
async def list_specs():
    """List all generated specs."""
    specs = []
    for f in sorted(_specs_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(f.read_text())
            specs.append({
                "filename": f.name,
                "title": data.get("info", {}).get("title", "Untitled"),
                "version": data.get("info", {}).get("version", "1.0.0"),
                "path_count": len(data.get("paths", {})),
                "url": f"/specs/{f.name}",
            })
        except Exception:
            pass
    return {"specs": specs}


# ── OpenMetadata ──────────────────────────────────────────────────────

@app.get("/api/openmetadata/health")
async def om_health():
    """Check OpenMetadata connectivity."""
    return await _om.health_check()


@app.get("/api/openmetadata/services")
async def om_list_services():
    """List API services in OpenMetadata."""
    services = await _om.list_api_services()
    return {"services": services}


@app.post("/api/openmetadata/push")
async def om_push(request: Request):
    """Push a generated spec to OpenMetadata."""
    body = await request.json()
    spec_id = body.get("spec_id")
    service_name = body.get("service_name", "swaggerlens-api")
    base_url = body.get("base_url", "http://localhost:8080")
    description = body.get("description", "Auto-generated by SwaggerLens")

    # Get spec
    spec = None
    if spec_id and spec_id in _spec_store:
        spec = _spec_store[spec_id]
    elif spec_id:
        for f in _specs_dir.glob(f"*_{spec_id}.json"):
            spec = json.loads(f.read_text())
            break

    if not spec:
        raise HTTPException(404, "Spec not found. Please generate a spec first.")

    result = await _om.push_spec_to_openmetadata(
        service_name=service_name,
        spec=spec,
        base_url=base_url,
        description=description,
    )

    return result


# ── Sample logs ───────────────────────────────────────────────────────

@app.get("/api/samples")
async def list_samples():
    """List available sample log files."""
    samples_dir = Path(__file__).resolve().parent.parent / "sample_logs"
    if not samples_dir.exists():
        return {"samples": []}

    samples = []
    for f in sorted(samples_dir.glob("*")):
        if f.is_file():
            lines = f.read_text(errors="replace").strip().splitlines()
            samples.append({
                "name": f.name,
                "lines": len(lines),
                "size_kb": round(f.stat().st_size / 1024, 1),
                "preview": lines[0] if lines else "",
            })
    return {"samples": samples}


@app.get("/api/samples/{filename}")
async def get_sample(filename: str):
    """Get sample log file content."""
    samples_dir = Path(__file__).resolve().parent.parent / "sample_logs"
    filepath = samples_dir / filename
    if not filepath.exists() or not filepath.is_file():
        raise HTTPException(404, "Sample file not found")
    return {"content": filepath.read_text(errors="replace")}
