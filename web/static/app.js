// VitalGrid — Dashboard Frontend v2
// SSE log streaming, scenario triggers, state polling for 6 agents

const logPanel = document.getElementById('logPanel');
let eventSource = null;

// ── SSE Connection ──────────────────────────────────
function connectSSE() {
    if (eventSource) eventSource.close();
    eventSource = new EventSource('/api/logs');

    eventSource.onopen = () => {
        document.getElementById('connectionStatus').textContent = '● LIVE';
        document.getElementById('connectionStatus').style.color = '#10b981';
    };

    eventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.source === 'heartbeat') return;
            addLogEntry(data);
        } catch (e) {
            console.error('SSE parse error:', e);
        }
    };

    eventSource.onerror = () => {
        document.getElementById('connectionStatus').textContent = '● RECONNECTING';
        document.getElementById('connectionStatus').style.color = '#f59e0b';
        setTimeout(connectSSE, 3000);
    };
}

// ── Log Panel ───────────────────────────────────────
function addLogEntry(data) {
    const entry = document.createElement('div');
    let sourceClass = `log-${data.source || 'system'}`;
    let extraClass = '';
    const msg = data.message || '';

    if (msg.includes('REJECT') || msg.includes('❌')) extraClass = 'log-reject';
    else if (msg.includes('ACCEPT') || msg.includes('✅') || msg.includes('🎉')) extraClass = 'log-accept';
    else if (msg.includes('💰') || msg.includes('COMMIT') || msg.includes('x402')) extraClass = 'log-commit';
    else if (msg.includes('💭') || msg.includes('AI')) extraClass = 'log-ai';
    else if (msg.includes('===') || msg.includes('───')) extraClass = 'log-separator';
    else if (msg.includes('🔎') || msg.includes('Discovery') || msg.includes('Found:')) extraClass = 'log-discovery';

    entry.className = `log-entry ${sourceClass} ${extraClass}`;

    const sourceNames = {
        'hospital': 'HOSP-A',
        'hospital-b': 'HOSP-B',
        'ambulance': 'AMB-A',
        'ambulance-b': 'AMB-B',
        'dispatcher': 'DISPATCH',
        'victim': 'VICTIM',
        'system': 'SYSTEM',
    };

    const sourceName = sourceNames[data.source] || data.source?.toUpperCase() || 'SYSTEM';

    entry.innerHTML = `
        <span class="log-time">${data.timestamp || '--:--:--'}</span>
        <span class="log-source">${sourceName}</span>
        <span class="log-msg">${escapeHtml(msg)}</span>
    `;

    logPanel.appendChild(entry);
    logPanel.scrollTop = logPanel.scrollHeight;

    while (logPanel.children.length > 500) {
        logPanel.removeChild(logPanel.firstChild);
    }
}

function clearLogs() {
    logPanel.innerHTML = `
        <div class="log-entry log-system">
            <span class="log-time">${new Date().toLocaleTimeString('en', { hour12: false })}</span>
            <span class="log-source">SYSTEM</span>
            <span class="log-msg">Log cleared</span>
        </div>
    `;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ── Scenario Triggers ───────────────────────────────
async function runScenario(id) {
    const btn = document.getElementById(`btn-scenario-${id}`);
    const allBtns = document.querySelectorAll('.scenario-btn');

    allBtns.forEach(b => { b.disabled = true; });
    btn.classList.add('loading');

    try {
        const response = await fetch(`/api/scenario/${id}`, { method: 'POST' });
        const data = await response.json();

        if (data.error) {
            addLogEntry({
                timestamp: new Date().toLocaleTimeString('en', { hour12: false }),
                message: `ERROR: ${data.error}`,
                source: 'system'
            });
        } else if (data.run_id) {
            await pollForResult(data.run_id);
        }

        await refreshState();
    } catch (err) {
        addLogEntry({
            timestamp: new Date().toLocaleTimeString('en', { hour12: false }),
            message: `Network error: ${err.message}`,
            source: 'system'
        });
    } finally {
        allBtns.forEach(b => { b.disabled = false; });
        btn.classList.remove('loading');
    }
}

async function pollForResult(runId) {
    const maxWait = 120000;
    const interval = 1000;
    const start = Date.now();
    while (Date.now() - start < maxWait) {
        try {
            const resp = await fetch(`/api/result/${runId}`);
            const data = await resp.json();
            if (data.status === 'complete' || data.status === 'error') return data;
        } catch (e) { /* ignore */ }
        await new Promise(resolve => setTimeout(resolve, interval));
    }
    return null;
}

async function resetAgents() {
    try {
        await fetch('/api/reset', { method: 'POST' });
        await refreshState();
    } catch (err) {
        console.error('Reset error:', err);
    }
}

// ── Agent State Polling ─────────────────────────────
async function refreshState() {
    try {
        const response = await fetch('/api/state');
        const state = await response.json();

        // Hospital A
        if (state.hospital_a) {
            updateMetric('hosp-a-beds', state.hospital_a.icu_beds, v => v <= 0 ? 'critical' : 'ok');
            updateMetric('hosp-a-trauma', `L${state.hospital_a.trauma_level}`);
            updateMetric('hosp-a-load', `${(state.hospital_a.current_load * 100).toFixed(0)}%`, v => parseFloat(v) >= 90 ? 'critical' : 'ok');
            flashCard('card-hosp-a');
        }

        // Hospital B
        if (state.hospital_b) {
            updateMetric('hosp-b-beds', state.hospital_b.icu_beds, v => v <= 0 ? 'critical' : 'ok');
            updateMetric('hosp-b-trauma', `L${state.hospital_b.trauma_level}`);
            updateMetric('hosp-b-load', `${(state.hospital_b.current_load * 100).toFixed(0)}%`, v => parseFloat(v) >= 90 ? 'critical' : 'ok');
            flashCard('card-hosp-b');
        }

        // Ambulance A
        if (state.ambulance_a) {
            updateMetric('amb-a-units', state.ambulance_a.available_units, v => v <= 0 ? 'critical' : 'ok');
            updateMetric('amb-a-speed', `${state.ambulance_a.avg_speed_kmph} km/h`);
            const equipA = document.getElementById('amb-a-equip');
            if (equipA && state.ambulance_a.equipment) equipA.textContent = state.ambulance_a.equipment.join(', ');
            flashCard('card-amb-a');
        }

        // Ambulance B
        if (state.ambulance_b) {
            updateMetric('amb-b-units', state.ambulance_b.available_units, v => v <= 0 ? 'critical' : 'ok');
            updateMetric('amb-b-speed', `${state.ambulance_b.avg_speed_kmph} km/h`);
            const equipB = document.getElementById('amb-b-equip');
            if (equipB && state.ambulance_b.equipment) equipB.textContent = state.ambulance_b.equipment.join(', ');
            flashCard('card-amb-b');
        }
    } catch (err) {
        console.error('State poll error:', err);
    }
}

function updateMetric(id, value, classifyFn) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = value;
    if (classifyFn) {
        el.className = `metric-value ${classifyFn(value)}`;
    }
}

function flashCard(id) {
    const card = document.getElementById(id);
    if (card) {
        card.classList.remove('flash');
        void card.offsetWidth;
        card.classList.add('flash');
    }
}

// ── Init ────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    clearLogs();
    connectSSE();
    refreshState();
    setInterval(refreshState, 5000);
});
