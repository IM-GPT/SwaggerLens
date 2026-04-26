/**
 * SwaggerLens — Frontend Application Logic
 * Handles the 5-step pipeline: Source → Parse → Generate → Preview → Push
 */

// ── State ─────────────────────────────────────────────────────────────
const state = {
    logText: '',
    endpoints: [],
    parseResult: null,
    specId: null,
    specUrl: null,
    specYaml: '',
    specJson: null,
    currentStep: 1,
    selectedSample: null,
};

// ── Init ──────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    checkHealth();
    loadSamples();
    setupTabSwitching();
    setupDropzone();
    setupButtons();
    loadSpecsLibrary();
});

// ── Specs Library ─────────────────────────────────────────────────────
async function loadSpecsLibrary() {
    const list = document.getElementById('specsList');
    try {
        const res = await fetch('/api/specs');
        const data = await res.json();
        
        if (!data.specs || data.specs.length === 0) {
            list.innerHTML = '<p class="hint">No generated specifications yet.</p>';
            return;
        }

        list.innerHTML = data.specs.map(s => `
            <div style="padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--radius); display: flex; justify-content: space-between; align-items: center; background: var(--bg-card);">
                <div>
                    <h3 style="margin: 0; font-size: 1.1rem; color: var(--text-primary);">${s.title} <span style="font-size: 0.8rem; color: var(--text-muted);">v${s.version}</span></h3>
                    <p style="margin: 0.25rem 0 0 0; font-size: 0.85rem; color: var(--text-muted);">File: ${s.filename} · ${s.path_count} Endpoints</p>
                </div>
                <div style="display: flex; gap: 0.5rem;">
                    <a href="/docs/${s.filename.replace('.json', '')}" target="_blank" class="btn btn-primary btn-sm">🌐 Swagger UI</a>
                    <a href="${s.url}" target="_blank" class="btn btn-secondary btn-sm">📄 Raw JSON</a>
                </div>
            </div>
        `).join('');
    } catch {
        list.innerHTML = '<p class="hint">Failed to load specs library.</p>';
    }
}

// ── Health checks ─────────────────────────────────────────────────────
async function checkHealth() {
    // Elasticsearch
    try {
        const res = await fetch('/api/es/health');
        const data = await res.json();
        const el = document.getElementById('esStatus');
        el.classList.toggle('connected', data.connected);
        el.classList.toggle('error', !data.connected);
    } catch {
        document.getElementById('esStatus').classList.add('error');
    }

    // OpenMetadata
    try {
        const res = await fetch('/api/openmetadata/health');
        const data = await res.json();
        const el = document.getElementById('omStatus');
        el.classList.toggle('connected', data.connected);
        el.classList.toggle('error', !data.connected);
    } catch {
        document.getElementById('omStatus').classList.add('error');
    }
}

// ── Tab switching ─────────────────────────────────────────────────────
function setupTabSwitching() {
    // Source tabs
    document.querySelectorAll('.source-tabs .tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;
            document.querySelectorAll('.source-tabs .tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.querySelectorAll('#panel1 .tab-content').forEach(c => c.classList.remove('active'));
            document.getElementById('tab-' + tabId).classList.add('active');
        });
    });

    // Swagger tabs
    document.querySelectorAll('.swagger-tabs .stab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.stab;
            document.querySelectorAll('.swagger-tabs .stab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.querySelectorAll('.stab-content').forEach(c => c.classList.remove('active'));
            document.getElementById('stab-' + tabId).classList.add('active');
        });
    });
}

// ── Dropzone ──────────────────────────────────────────────────────────
function setupDropzone() {
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('fileInput');

    dropzone.addEventListener('click', () => fileInput.click());

    dropzone.addEventListener('dragover', e => {
        e.preventDefault();
        dropzone.classList.add('drag-over');
    });

    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('drag-over');
    });

    dropzone.addEventListener('drop', e => {
        e.preventDefault();
        dropzone.classList.remove('drag-over');
        if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
    });

    fileInput.addEventListener('change', () => {
        if (fileInput.files.length) handleFile(fileInput.files[0]);
    });

    document.getElementById('clearFile').addEventListener('click', () => {
        state.logText = '';
        document.getElementById('fileInfo').style.display = 'none';
        document.getElementById('dropzone').style.display = 'block';
        fileInput.value = '';
    });
}

function handleFile(file) {
    const reader = new FileReader();
    reader.onload = e => {
        state.logText = e.target.result;
        document.getElementById('fileName').textContent = file.name;
        document.getElementById('fileSize').textContent = formatBytes(file.size);
        document.getElementById('fileInfo').style.display = 'flex';
        document.getElementById('dropzone').style.display = 'none';
    };
    reader.readAsText(file);
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

// ── Samples ───────────────────────────────────────────────────────────
async function loadSamples() {
    try {
        const res = await fetch('/api/samples');
        const data = await res.json();
        const list = document.getElementById('samplesList');

        if (!data.samples || data.samples.length === 0) {
            list.innerHTML = '<p class="hint">No sample files found</p>';
            return;
        }

        list.innerHTML = data.samples.map(s => `
            <div class="sample-item" data-name="${s.name}">
                <div class="sample-info">
                    <span class="sample-name">📄 ${s.name}</span>
                    <span class="sample-meta">${s.lines} lines · ${s.size_kb} KB</span>
                </div>
            </div>
        `).join('');

        list.querySelectorAll('.sample-item').forEach(item => {
            item.addEventListener('click', async () => {
                list.querySelectorAll('.sample-item').forEach(i => i.classList.remove('selected'));
                item.classList.add('selected');
                state.selectedSample = item.dataset.name;

                // Load sample content
                const res = await fetch(`/api/samples/${item.dataset.name}`);
                const data = await res.json();
                state.logText = data.content;
            });
        });
    } catch {
        document.getElementById('samplesList').innerHTML = '<p class="hint">Failed to load samples</p>';
    }
}

// ── Buttons ───────────────────────────────────────────────────────────
function setupButtons() {
    document.getElementById('parseBtn').addEventListener('click', handleParse);
    document.getElementById('generateBtn').addEventListener('click', handleGenerate);
    document.getElementById('pushToOM').addEventListener('click', handlePushToOM);
    document.getElementById('downloadYaml').addEventListener('click', downloadYaml);
    document.getElementById('downloadJson').addEventListener('click', downloadJson);

    document.getElementById('downloadJson').addEventListener('click', downloadJson);
    document.getElementById('esRefreshIndices').addEventListener('click', loadESIndices);
    document.getElementById('refreshSpecsBtn').addEventListener('click', loadSpecsLibrary);
}

// ── Step management ───────────────────────────────────────────────────
function setStep(stepNum) {
    state.currentStep = stepNum;
    document.querySelectorAll('.step').forEach(s => {
        const n = parseInt(s.dataset.step);
        s.classList.remove('active', 'done');
        if (n < stepNum) s.classList.add('done');
        if (n === stepNum) s.classList.add('active');
    });

    document.querySelectorAll('.step-connector').forEach((c, i) => {
        c.classList.toggle('done', i < stepNum - 1);
    });
}

// ── Parse ─────────────────────────────────────────────────────────────
async function handleParse() {
    const btn = document.getElementById('parseBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="gen-spinner"></span> Parsing...';

    // Determine source
    const activeTab = document.querySelector('.source-tabs .tab-btn.active').dataset.tab;
    let result;

    try {
        if (activeTab === 'paste') {
            state.logText = document.getElementById('logTextArea').value;
        } else if (activeTab === 'elasticsearch') {
            // Fetch from ES first
            const index = document.getElementById('esIndex').value;
            const size = document.getElementById('esSize').value;
            const formData = new FormData();
            formData.append('index', index);
            formData.append('size', size);
            const res = await fetch('/api/es/fetch', { method: 'POST', body: formData });
            result = await res.json();
        }

        if (!result) {
            if (!state.logText) {
                alert('Please provide log content first (upload a file, paste text, or select a sample).');
                btn.disabled = false;
                btn.innerHTML = '<span class="btn-icon-left">🔍</span> Parse & Discover Endpoints';
                return;
            }

            const formData = new FormData();
            formData.append('log_text', state.logText);
            const res = await fetch('/api/parse/text', { method: 'POST', body: formData });
            result = await res.json();
        }

        state.parseResult = result;
        state.endpoints = result.endpoints || [];

        // Update stats
        document.getElementById('statTotal').textContent = result.parsed_lines || 0;
        document.getElementById('statEndpoints').textContent = state.endpoints.length;
        document.getElementById('statFormat').textContent = result.detected_format || '-';

        // Populate endpoints table
        renderEndpoints(state.endpoints);

        // Show panel 2
        document.getElementById('panel2').style.display = 'block';
        document.getElementById('panel2').scrollIntoView({ behavior: 'smooth', block: 'start' });
        setStep(2);
    } catch (err) {
        alert('Parse error: ' + err.message);
    }

    btn.disabled = false;
    btn.innerHTML = '<span class="btn-icon-left">🔍</span> Parse & Discover Endpoints';
}

function renderEndpoints(endpoints) {
    const tbody = document.getElementById('endpointsBody');
    tbody.innerHTML = endpoints.map(ep => {
        const statusBadges = Object.entries(ep.status_codes || {}).map(([code, count]) => {
            const cls = code.startsWith('2') ? 'status-2xx' : code.startsWith('3') ? 'status-3xx' : code.startsWith('4') ? 'status-4xx' : 'status-5xx';
            return `<span class="status-badge ${cls}">${code} (${count})</span>`;
        }).join('');

        const avgTime = ep.avg_response_time_ms ? `${ep.avg_response_time_ms}ms` : '-';

        return `<tr>
            <td><span class="method-badge method-${ep.method}">${ep.method}</span></td>
            <td><span class="endpoint-path">${ep.normalized_path}</span></td>
            <td>${ep.hit_count}</td>
            <td><div class="status-badges">${statusBadges}</div></td>
            <td>${avgTime}</td>
        </tr>`;
    }).join('');
}

// ── Generate ──────────────────────────────────────────────────────────
async function handleGenerate() {
    const btn = document.getElementById('generateBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="gen-spinner"></span> Generating...';

    // Show panel 3
    document.getElementById('panel3').style.display = 'block';
    document.getElementById('panel3').scrollIntoView({ behavior: 'smooth', block: 'start' });
    setStep(3);

    // Reset Status and Spinner
    document.getElementById('genStatusText').textContent = 'Generating with Gemini...';
    document.querySelector('#genStatus .gen-spinner').style.display = 'inline-block';

    const yamlOutput = document.getElementById('yamlOutput');
    yamlOutput.textContent = '';

    const progressFill = document.getElementById('progressFill');
    progressFill.style.width = '10%';

    const body = {
        service_name: document.getElementById('serviceName').value || 'my-api',
        service_description: document.getElementById('serviceDesc').value || 'Auto-generated API documentation',
        base_url: document.getElementById('baseUrl').value || 'http://localhost:8080',
        endpoints: state.endpoints,
    };

    try {
        const res = await fetch('/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        const data = await res.json();

        state.specId = data.spec_id;
        state.specUrl = data.spec_url;
        state.specYaml = data.spec_yaml;
        state.specJson = data.spec_json;

        yamlOutput.textContent = data.spec_yaml;
        progressFill.style.width = '100%';
        document.getElementById('genStatusText').textContent = data.is_valid ? '✅ Generation Complete' : '⚠️ Generated (with warnings)';
        document.querySelector('#genStatus .gen-spinner').style.display = 'none';
        
        // Add Hosted Link to output area
        const hostedLink = `\n\n# 🌐 API Documentation is hosted at:\n# Swagger UI: http://localhost:8010/docs/${data.spec_id}\n# Raw JSON: http://localhost:8010/api/specs/${data.spec_id}\n`;
        yamlOutput.textContent = hostedLink + data.spec_yaml;

        showSwaggerPreview();
    } catch (e) {
        yamlOutput.textContent = 'Error: ' + e.message;
        document.getElementById('genStatusText').textContent = '❌ Generation Failed';
        document.querySelector('#genStatus .gen-spinner').style.display = 'none';
    }

    btn.disabled = false;
    btn.innerHTML = '<span class="btn-icon-left">✨</span> Generate Swagger with AI';
}

async function loadSpec(specId) {
    try {
        const res = await fetch(`/api/specs/${specId}`);
        state.specJson = await res.json();
        state.specYaml = jsyaml_dump(state.specJson);
    } catch {}
}

function showSwaggerPreview() {
    document.getElementById('panel4').style.display = 'block';
    document.getElementById('panel4').scrollIntoView({ behavior: 'smooth', block: 'start' });
    setStep(4);

    // Validation badge
    const badge = document.getElementById('validBadge');
    const validText = document.getElementById('validText');
    if (state.specJson && state.specJson.openapi) {
        badge.classList.add('valid');
        badge.classList.remove('invalid');
        validText.textContent = 'Valid OpenAPI 3.0';
    } else {
        badge.classList.add('invalid');
        badge.classList.remove('valid');
        validText.textContent = 'Validation issues';
    }

    // YAML source view
    document.getElementById('yamlSource').textContent = state.specYaml || JSON.stringify(state.specJson, null, 2);

    // Swagger UI
    if (state.specJson && typeof SwaggerUIBundle !== 'undefined') {
        try {
            SwaggerUIBundle({
                spec: state.specJson,
                dom_id: '#swaggerUIContainer',
                presets: [SwaggerUIBundle.presets.apis],
                layout: 'BaseLayout',
                defaultModelsExpandDepth: -1,
            });
        } catch {}
    }
}

// ── Simple YAML dump (for display, no dependency) ─────────────────────
function jsyaml_dump(obj, indent = 0) {
    // Simplified YAML serialization for display purposes
    return JSON.stringify(obj, null, 2);
}

// ── Downloads ─────────────────────────────────────────────────────────
function downloadYaml() {
    if (!state.specYaml && !state.specJson) return;
    const content = state.specYaml || JSON.stringify(state.specJson, null, 2);
    downloadFile(content, 'swagger-spec.yaml', 'text/yaml');
}

function downloadJson() {
    if (!state.specJson) return;
    downloadFile(JSON.stringify(state.specJson, null, 2), 'swagger-spec.json', 'application/json');
}

function downloadFile(content, filename, type) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

// ── Push to OpenMetadata ──────────────────────────────────────────────
async function handlePushToOM() {
    const btn = document.getElementById('pushToOM');
    btn.disabled = true;
    btn.innerHTML = '<span class="gen-spinner"></span> Pushing...';

    document.getElementById('panel5').style.display = 'block';
    document.getElementById('panel5').scrollIntoView({ behavior: 'smooth', block: 'start' });
    setStep(5);

    const statusIcon = document.getElementById('omStatusCard').querySelector('.om-status-icon');
    statusIcon.textContent = '⏳';

    try {
        const res = await fetch('/api/openmetadata/push', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                spec_id: state.specId,
                service_name: document.getElementById('serviceName').value || 'swaggerlens-api',
                base_url: document.getElementById('baseUrl').value || 'http://localhost:8080',
                description: document.getElementById('serviceDesc').value || 'Auto-generated by SwaggerLens',
            }),
        });

        const data = await res.json();

        // Update UI
        statusIcon.textContent = data.service ? '✅' : '❌';
        statusIcon.style.animation = 'none';
        document.getElementById('omPushTitle').textContent = data.service ? 'Published to OpenMetadata!' : 'Push failed';
        document.getElementById('omPushDesc').textContent = data.service
            ? `Service "${data.service.name}" created with ${data.collections_created} collections and ${data.endpoints_created} endpoints`
            : (data.errors && data.errors[0]) || 'Unknown error';

        if (data.service && (data.service.fqn || data.service.name)) {
            const pathName = data.service.fqn || data.service.name;
            document.getElementById('openOMLink').href = `http://localhost:8585/service/apiServices/${pathName}?showDeletedTables=false`;
        }

        // Show results
        document.getElementById('omResults').style.display = 'block';
        document.getElementById('omServiceName').textContent = data.service?.name || '-';
        document.getElementById('omCollections').textContent = data.collections_created || 0;
        document.getElementById('omEndpoints').textContent = data.endpoints_created || 0;

        // Show errors if any
        if (data.errors && data.errors.length > 0) {
            document.getElementById('omErrors').style.display = 'block';
            document.getElementById('omErrorList').innerHTML = data.errors.map(e => `<li>${e}</li>`).join('');
        }

    } catch (err) {
        document.querySelector('.om-status-icon').textContent = '❌';
        document.getElementById('omPushTitle').textContent = 'Connection failed';
        document.getElementById('omPushDesc').textContent = err.message;
    }

    btn.disabled = false;
    btn.innerHTML = '<span class="btn-icon-left">🚀</span> Push to OpenMetadata';
}

// ── Elasticsearch ─────────────────────────────────────────────────────
async function loadESIndices() {
    const list = document.getElementById('esIndicesList');
    list.innerHTML = '<p class="hint">Loading...</p>';

    try {
        const res = await fetch('/api/es/indices');
        const data = await res.json();

        if (!data.indices || data.indices.length === 0) {
            list.innerHTML = '<p class="hint">No indices found. Check if Elasticsearch is running.</p>';
            return;
        }

        list.innerHTML = data.indices.map(idx => `
            <div class="es-index-item" data-index="${idx.index}">
                <span>${idx.index}</span>
                <span style="color:var(--text-muted);font-size:0.75rem">${idx['docs.count'] || 0} docs · ${idx['store.size'] || '-'}</span>
            </div>
        `).join('');

        list.querySelectorAll('.es-index-item').forEach(item => {
            item.addEventListener('click', () => {
                list.querySelectorAll('.es-index-item').forEach(i => i.classList.remove('selected'));
                item.classList.add('selected');
                document.getElementById('esIndex').value = item.dataset.index;
            });
        });
    } catch {
        list.innerHTML = '<p class="hint">Failed to connect to Elasticsearch.</p>';
    }
}
