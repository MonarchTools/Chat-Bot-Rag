// Navigation
function showPage(pageName) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    const target = document.getElementById('page-' + pageName);
    if (target) target.classList.add('active');
    if (pageName === 'knowledge') loadDocuments();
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
            addMessage('assistant', '🤖 دستیار', data.answer, true);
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

function addMessage(type, sender, content, isMarkdown) {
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
    contentDiv.innerHTML = content.replace(/\n/g, '<br>');

    messageDiv.appendChild(header);
    messageDiv.appendChild(contentDiv);
    container.appendChild(messageDiv);
    container.scrollTop = container.scrollHeight;
    return id;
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
    status.textContent = '⏳ در حال آپلود...';
    status.className = 'upload-status';

    const reader = new FileReader();
    reader.onload = async function(e) {
        const base64 = e.target.result.split(',')[1];
        try {
            const result = await pywebview.api.upload_file(file.name, base64);
            const data = JSON.parse(result);
            if (data.success) {
                status.textContent = '✅ فایل «' + file.name + '» اضافه شد (' + data.chunks + ' قطعه)';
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

// Documents
async function loadDocuments() {
    try {
        const result = await pywebview.api.get_documents();
        const data = JSON.parse(result);
        const container = document.getElementById('documents-list');
        container.innerHTML = '';

        if (!data.success || !data.documents || data.documents.length === 0) {
            container.innerHTML = '<p class="empty-text">هنوز سندی اضافه نشده است.</p>';
            return;
        }

        data.documents.forEach(function(doc) {
            const item = document.createElement('div');
            item.className = 'document-item';
            item.innerHTML = '<div class="document-info"><div class="document-name">📄 ' + doc.filename + '</div><div class="document-meta">نوع: ' + doc.extension + ' | قطعات: ' + doc.chunks_count + ' | اندازه: ' + doc.size.toLocaleString() + ' بایت</div></div><button class="btn btn-danger" onclick="deleteDocument(\'' + doc.id + '\')">🗑 حذف</button>';
            container.appendChild(item);
        });
    } catch (error) {
        console.error('Load documents error:', error);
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
        } else {
            alert('خطا: ' + data.error);
        }
    } catch (error) {
        alert('خطا: ' + error);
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