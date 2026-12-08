let dailyChart = null;

// Navigation
function showPage(pageName) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    const target = document.getElementById('page-' + pageName);
    if (target) target.classList.add('active');
    if (pageName === 'knowledge') { loadDocuments(); loadTags(); }
    if (pageName === 'stats') loadStats();
    if (pageName === 'settings') loadApiSettings();
}

// Chat
function handleKeyPress(event) {
    if (event.key === 'Enter') sendMessage();
}

async function sendMessage() {
    const input = document.getElementById('message-input');
    const sendBtn = document.getElementById('send-btn');
    const question = input.value.trim();
    if (!question) return;

    input.value = '';
    sendBtn.disabled = true;
    updateStatus('processing', '● Processing...');

    addMessage('user', '👤 شما', question);
    const typingId = addMessage('typing', '🤖 دستیار', '⏳ در حال فکر کردن...');

    try {
        const result = await pywebview.api.send_message(question);
        const data = JSON.parse(result);
        removeMessage(typingId);

        if (data.success) {
            addMessage('assistant', '🤖 دستیار', data.answer, true, data.query_index);
            updateStatus('connected', '● Connected');
        } else {
            addMessage('system', '⚙️ سیستم', '❌ خطا: ' + data.error);
            updateStatus('error', '● Error');
        }
    } catch (error) {
        removeMessage(typingId);
        addMessage('system', '⚙️ سیستم', '❌ خطا در ارتباط: ' + error);
        updateStatus('error', '● Error');
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

function addMessage(type, sender, content, isMarkdown, queryIndex) {
    const container = document.getElementById('chat-container');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message ' + type;
    const id = 'msg-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9);
    messageDiv.id = id;

    const header = document.createElement('div');
    header.className = 'message-header';
    const parts = sender.split(' ');
    header.innerHTML = '<span class="avatar">' + parts[0] + '</span><span class="sender-name">' + parts.slice(1).join(' ') + '</span>';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';

    if (isMarkdown) {
        let processed = content.replace(/\n/g, '<br>');
        processed = processed.replace(
            /\[👁 مشاهده\]\(source:([^:]+):(\d+)\)/g,
            '<a class="source-link" onclick="showSource(\'$1\', $2)">👁 مشاهده متن</a>'
        );
        contentDiv.innerHTML = processed;
    } else {
        contentDiv.innerHTML = content.replace(/\n/g, '<br>');
    }

    messageDiv.appendChild(header);
    messageDiv.appendChild(contentDiv);

    if (type === 'assistant' && queryIndex !== undefined) {
        const feedbackBar = document.createElement('div');
        feedbackBar.className = 'feedback-bar';
        feedbackBar.innerHTML = `
            <button class="feedback-btn" onclick="giveFeedback(${queryIndex}, 'like', this)">👍 مفید بود</button>
            <button class="feedback-btn" onclick="giveFeedback(${queryIndex}, 'dislike', this)">👎 مفید نبود</button>
        `;
        messageDiv.appendChild(feedbackBar);
    }

    container.appendChild(messageDiv);
    container.scrollTop = container.scrollHeight;
    return id;
}

async function giveFeedback(queryIndex, feedback, btn) {
    try {
        await pywebview.api.record_feedback(queryIndex, feedback);
        const bar = btn.parentElement;
        bar.querySelectorAll('.feedback-btn').forEach(b => {
            b.classList.remove('liked', 'disliked');
        });
        btn.classList.add(feedback === 'like' ? 'liked' : 'disliked');
    } catch (error) {
        console.error('Feedback error:', error);
    }
}

function removeMessage(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function updateStatus(state, text) {
    const status = document.getElementById('status');
    status.textContent = text;
    status.className = 'status ' + state;
}

async function testConnection() {
    updateStatus('processing', '● Connecting...');
    try {
        const result = await pywebview.api.test_connection();
        const data = JSON.parse(result);
        if (data.success) {
            updateStatus('connected', '● Connected');
            addMessage('system', '⚙️ سیستم', '✅ اتصال با موفقیت برقرار شد.');
        } else {
            updateStatus('error', '● Error');
            addMessage('system', '⚙️ سیستم', '❌ خطا: ' + data.error);
        }
    } catch (error) {
        updateStatus('error', '● Error');
    }
}

// File Upload
function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;
    const status = document.getElementById('upload-status');
    status.textContent = '⏳ در حال آپلود و دسته‌بندی خودکار...';
    status.className = 'upload-status';

    const reader = new FileReader();
    reader.onload = async function(e) {
        const base64 = e.target.result.split(',')[1];
        try {
            const result = await pywebview.api.upload_file(file.name, base64);
            const data = JSON.parse(result);
            if (data.success) {
                const tagsText = data.tags ? data.tags.join('، ') : 'عمومی';
                status.textContent = '✅ فایل «' + file.name + '» اضافه شد (' + data.chunks + ' قطعه) | تگ: ' + tagsText;
                status.className = 'upload-status success';
                loadDocuments();
            } else {
                status.textContent = '❌ خطا: ' + data.error;
                status.className = 'upload-status error';
            }
        } catch (error) {
            status.textContent = '❌ خطا: ' + error;
            status.className = 'upload-status error';
        }
    };
    reader.readAsDataURL(file);
}

document.addEventListener('DOMContentLoaded', function() {
    const uploadZone = document.getElementById('upload-zone');
    if (uploadZone) {
        uploadZone.addEventListener('dragover', function(e) {
            e.preventDefault();
            uploadZone.style.borderColor = '#2563eb';
        });
        uploadZone.addEventListener('dragleave', function() {
            uploadZone.style.borderColor = '#444';
        });
        uploadZone.addEventListener('drop', function(e) {
            e.preventDefault();
            uploadZone.style.borderColor = '#444';
            const file = e.dataTransfer.files[0];
            if (file) {
                const input = document.getElementById('file-input');
                const dt = new DataTransfer();
                dt.items.add(file);
                input.files = dt.files;
                handleFileSelect({ target: input });
            }
        });
    }
    document.getElementById('message-input').focus();
});

// Documents with tag filter
async function loadDocuments() {
    try {
        const tagFilter = document.getElementById('tag-filter').value || 'all';
        const result = await pywebview.api.get_documents(tagFilter);
        const data = JSON.parse(result);
        const container = document.getElementById('documents-list');
        container.innerHTML = '';

        if (!data.success || !data.documents || data.documents.length === 0) {
            container.innerHTML = '<p class="empty-text">هنوز سندی اضافه نشده است.</p>';
            return;
        }

        data.documents.forEach(function(doc) {
            const tags = doc.tags || ['عمومی'];
            const tagsHtml = tags.map(t => '<span class="modal-tag">' + t + '</span>').join('');
            const item = document.createElement('div');
            item.className = 'document-item';
            item.innerHTML = `
                <div class="document-info">
                    <div class="document-name">📄 ${doc.filename}</div>
                    <div class="document-meta">
                        نوع: ${doc.extension} | قطعات: ${doc.chunks_count} | اندازه: ${doc.size.toLocaleString()} بایت
                    </div>
                    <div class="document-tags">${tagsHtml}</div>
                </div>
                <button class="btn btn-danger" onclick="deleteDocument('${doc.id}')">🗑 حذف</button>
            `;
            container.appendChild(item);
        });
    } catch (error) {
        console.error('Load documents error:', error);
    }
}

async function loadTags() {
    try {
        const result = await pywebview.api.get_all_tags();
        const data = JSON.parse(result);
        const select = document.getElementById('tag-filter');
        if (!select) return;
        select.innerHTML = '<option value="all">همه</option>';
        if (data.success && data.tags) {
            data.tags.forEach(function(tag) {
                const opt = document.createElement('option');
                opt.value = tag;
                opt.textContent = tag;
                select.appendChild(opt);
            });
        }
    } catch (error) {
        console.error('Load tags error:', error);
    }
}

async function deleteDocument(docId) {
    if (!confirm('آیا می‌خواهید این سند حذف شود؟')) return;
    try {
        const result = await pywebview.api.delete_document(docId);
        const data = JSON.parse(result);
        if (data.success) {
            alert('سند حذف شد');
            loadDocuments();
            loadTags();
        } else {
            alert('خطا: ' + data.error);
        }
    } catch (error) {
        alert('خطا: ' + error);
    }
}

// Source Preview Modal
async function showSource(docId, chunkIndex) {
    const modal = document.getElementById('source-modal');
    const title = document.getElementById('modal-title');
    const tagsDiv = document.getElementById('modal-tags');
    const textDiv = document.getElementById('modal-text');

    title.textContent = '⏳ در حال بارگذاری...';
    tagsDiv.innerHTML = '';
    textDiv.textContent = '';
    modal.classList.add('active');

    try {
        const result = await pywebview.api.get_source_content(docId, chunkIndex);
        const data = JSON.parse(result);
        if (data.success) {
            title.textContent = '📄 ' + data.filename + ' - بخش ' + data.chunk_index;
            tagsDiv.innerHTML = (data.tags || []).map(t => '<span class="modal-tag">' + t + '</span>').join('');
            textDiv.textContent = data.content;
        } else {
            title.textContent = '❌ خطا';
            textDiv.textContent = data.error || 'منبع پیدا نشد';
        }
    } catch (error) {
        title.textContent = '❌ خطا';
        textDiv.textContent = error;
    }
}

function closeModal() {
    document.getElementById('source-modal').classList.remove('active');
}

document.addEventListener('click', function(e) {
    const modal = document.getElementById('source-modal');
    if (e.target === modal) closeModal();
});

// Stats Page
async function loadStats() {
    try {
        const result = await pywebview.api.get_stats();
        const data = JSON.parse(result);
        if (!data.success) return;

        const s = data.stats;
        document.getElementById('stat-total').textContent = s.total_queries;
        document.getElementById('stat-found').textContent = s.found_context;
        document.getElementById('stat-no-context').textContent = s.no_context;
        document.getElementById('stat-likes').textContent = s.likes;
        document.getElementById('stat-dislikes').textContent = s.dislikes;

        const accuracy = s.total_queries > 0
            ? Math.round((s.found_context / s.total_queries) * 100)
            : 0;
        document.getElementById('stat-accuracy').textContent = accuracy + '%';

        const topDiv = document.getElementById('top-questions');
        if (s.top_questions && s.top_questions.length > 0) {
            topDiv.innerHTML = s.top_questions.map((item, i) => `
                <div class="top-question-item">
                    <span style="color:#9ca3af; margin-left:8px;">${i + 1}.</span>
                    <span class="q-text">${item.q}</span>
                    <span class="q-count">${item.count}×</span>
                </div>
            `).join('');
        } else {
            topDiv.innerHTML = '<p class="empty-text">هنوز داده‌ای ثبت نشده است.</p>';
        }

        renderDailyChart(s.daily);
    } catch (error) {
        console.error('Load stats error:', error);
    }
}

function renderDailyChart(daily) {
    const ctx = document.getElementById('dailyChart');
    if (!ctx) return;

    if (dailyChart) dailyChart.destroy();

    const labels = Object.keys(daily).map(d => {
        const date = new Date(d);
        return date.toLocaleDateString('fa-IR', { month: 'short', day: 'numeric' });
    });
    const values = Object.values(daily);

    dailyChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'تعداد پرسش',
                data: values,
                borderColor: '#2563eb',
                backgroundColor: 'rgba(37, 99, 235, 0.2)',
                borderWidth: 2,
                fill: true,
                tension: 0.4,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#ffffff', font: { family: 'Tahoma' } } }
            },
            scales: {
                x: { ticks: { color: '#9ca3af', font: { family: 'Tahoma' } }, grid: { color: '#333' } },
                y: { ticks: { color: '#9ca3af', font: { family: 'Tahoma' }, stepSize: 1 }, grid: { color: '#333' }, beginAtZero: true }
            }
        }
    });
}

// Clear Stats
async function clearStats() {
    if (!confirm('⚠️ آیا مطمئن هستید که می‌خواهید تمام آمار پاک شود؟\nاین عمل قابل بازگشت نیست.')) return;
    
    try {
        const result = await pywebview.api.clear_stats();
        const data = JSON.parse(result);
        if (data.success) {
            alert('✅ آمار با موفقیت پاک شد.');
            loadStats();
        } else {
            alert('❌ خطا: ' + data.error);
        }
    } catch (error) {
        alert('❌ خطا در پاک کردن: ' + error);
    }
}

// Settings
async function saveSettings() {
    const chunkSize = document.getElementById('chunk-size').value;
    const topK = document.getElementById('top-k').value;
    const threshold = document.getElementById('threshold').value;

    try {
        const result = await pywebview.api.save_rag_settings(chunkSize, topK, threshold);
        const data = JSON.parse(result);
        if (data.success) {
            alert('✅ تنظیمات RAG ذخیره شد.\nبرای اعمال تغییرات، برنامه را ری‌استارت کن.');
        } else {
            alert('❌ خطا: ' + data.error);
        }
    } catch (error) {
        alert('❌ خطا در ذخیره: ' + error);
    }
}

// API Settings
async function loadApiSettings() {
    try {
        const result = await pywebview.api.get_api_settings();
        const data = JSON.parse(result);
        if (data.success) {
            document.getElementById('api-key').value = data.settings.api_key || '';
            document.getElementById('base-url').value = data.settings.base_url || '';
            document.getElementById('model').value = data.settings.model || '';
        }
    } catch (error) {
        console.error('Load API settings error:', error);
    }
}

async function saveApiSettings() {
    const apiKey = document.getElementById('api-key').value.trim();
    const baseUrl = document.getElementById('base-url').value.trim();
    const model = document.getElementById('model').value.trim();

    if (!apiKey) {
        alert('❌ کلید API نمی‌تواند خالی باشد.');
        return;
    }

    try {
        const result = await pywebview.api.save_api_settings(apiKey, baseUrl, model);
        const data = JSON.parse(result);
        if (data.success) {
            alert('✅ تنظیمات API ذخیره شد.\nبرنامه را ری‌استارت کن تا تغییرات اعمال شود.');
        } else {
            alert('❌ خطا: ' + data.error);
        }
    } catch (error) {
        alert('❌ خطا در ذخیره: ' + error);
    }
}