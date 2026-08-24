// Syntax highlighting for JSON output
function syntaxHighlight(json) {
    if (typeof json != 'string') {
        json = JSON.stringify(json, undefined, 2);
    }
    json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
        var cls = 'json-number';
        if (/^"/.test(match)) {
            if (/:$/.test(match)) {
                cls = 'json-key';
            } else {
                cls = 'json-string';
            }
        } else if (/true|false/.test(match)) {
            cls = 'json-boolean';
        } else if (/null/.test(match)) {
            cls = 'json-null';
        }
        return '<span class="' + cls + '">' + match + '</span>';
    });
}

// Function to simulate agent pipeline progression
async function processTicket(ticketId, cardElement) {
    // UI Reset
    document.querySelectorAll('.ticket-card').forEach(c => c.classList.remove('active'));
    cardElement.classList.add('active');
    
    document.getElementById('active-ticket-display').classList.remove('hidden');
    document.getElementById('active-ticket-id').textContent = ticketId;
    
    document.getElementById('final-resolution').classList.add('hidden');
    
    const stages = ['triage', 'extraction', 'retrieval', 'drafting'];
    stages.forEach(stage => {
        document.getElementById(`stage-${stage}`).classList.remove('processing', 'completed');
        document.getElementById(`output-${stage}`).innerHTML = 'Waiting...';
        document.querySelector(`#stage-${stage} .stage-loader`).classList.add('hidden');
    });

    try {
        const response = await fetch('/tickets', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ ticket_id: ticketId })
        });
        
        const data = await response.json();

        // Handle server-side errors returned as JSON
        if (!response.ok || data.status === 'error') {
            const errMsg = data.message || 'Unknown server error';
            document.getElementById('output-triage').innerHTML = `<span style="color:#ff6b6b; font-weight:600;">❌ Pipeline failed: ${errMsg}</span>`;
            return;
        }

        // Simulate progressive loading for wow factor
        await animateStage('triage', data.triage, 1000);
        await animateStage('extraction', data.extraction, 1200);
        await animateStage('retrieval', data.retrieval, 1500);
        await animateStage('drafting', data.draft, 1800);

        // Show final resolution
        setTimeout(() => {
            document.getElementById('final-resolution').classList.remove('hidden');
            document.getElementById('resolution-text').innerHTML = marked.parse(data.draft.draft_response || '');
            document.getElementById('res-confidence').textContent = data.draft.confidence_score ?? 'N/A';
            const citations = data.draft.citations;
            document.getElementById('res-citations').textContent =
                (citations && citations.length > 0) ? citations.join(', ') : 'None';
            // Show needs human review badge
            const reviewBadge = document.getElementById('res-review-badge');
            if (reviewBadge) {
                if (data.draft.needs_human_review) {
                    reviewBadge.textContent = '⚠️ Human Review Required';
                    reviewBadge.style.display = 'inline-block';
                    reviewBadge.style.color = '#f59e0b';
                    reviewBadge.style.background = 'rgba(245,158,11,0.1)';
                    reviewBadge.style.border = '1px solid rgba(245,158,11,0.3)';
                    reviewBadge.style.borderRadius = '999px';
                    reviewBadge.style.padding = '0.25rem 0.75rem';
                    reviewBadge.style.fontSize = '0.8rem';
                } else {
                    reviewBadge.textContent = '✅ Auto-Resolved';
                    reviewBadge.style.display = 'inline-block';
                    reviewBadge.style.color = '#10b981';
                    reviewBadge.style.background = 'rgba(16,185,129,0.1)';
                    reviewBadge.style.border = '1px solid rgba(16,185,129,0.3)';
                    reviewBadge.style.borderRadius = '999px';
                    reviewBadge.style.padding = '0.25rem 0.75rem';
                    reviewBadge.style.fontSize = '0.8rem';
                }
            }
        }, 500);

    } catch (error) {
        console.error('Error processing ticket:', error);
        document.getElementById('output-triage').innerHTML = `<span style="color:#ff6b6b; font-weight:600;">❌ Network error: ${error.message}</span>`;
    }
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function animateStage(stageName, stageData, delayMs) {
    const stageEl = document.getElementById(`stage-${stageName}`);
    const outputEl = document.getElementById(`output-${stageName}`);
    const loaderEl = stageEl.querySelector('.stage-loader');
    
    // Start processing
    stageEl.classList.add('processing');
    loaderEl.classList.remove('hidden');
    outputEl.innerHTML = '<span style="color: var(--text-secondary); font-style: italic;">Agent is thinking...</span>';
    
    await delay(delayMs);
    
    // Complete
    stageEl.classList.remove('processing');
    stageEl.classList.add('completed');
    loaderEl.classList.add('hidden');
    
    // Format JSON with syntax highlighting
    outputEl.innerHTML = '<pre><code>' + syntaxHighlight(stageData) + '</code></pre>';
}
