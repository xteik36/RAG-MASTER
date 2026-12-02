// ── Config ────────────────────────────────────────────────────────────
const API_URL = window.location.origin;
const REQUEST_TIMEOUT = 120_000;
const STORAGE_KEY = "legalbot.conversations.v1";
const MAX_CONVERSATIONS = 30;
const FOLLOW_UP_QUESTIONS = [
    "Mức xử lý vi phạm là gì?",
    "Văn bản nào quy định vấn đề này?",
    "Có trường hợp ngoại lệ nào không?",
];

// ── State ─────────────────────────────────────────────────────────────
let conversations = [];
let sessionId = generateId();
let messages = [];
let isLoading = false;

// ── DOM refs ──────────────────────────────────────────────────────────
const $ = (sel) => document.querySelector(sel);
const chatArea          = $("#chatArea");
const welcomeScreen     = $("#welcomeScreen");
const messagesContainer = $("#messagesContainer");
const messageInput      = $("#messageInput");
const sendBtn           = $("#sendBtn");
const newChatBtn        = $("#newChatBtn");
const conversationList  = $("#conversationList");
const sessionIdEl       = $("#sessionId");
const messageCountEl    = $("#messageCount");
const charCountEl       = $("#charCount");
const statusDot         = $(".status-dot");
const statusText        = $(".status-indicator span");
const sidebar           = $("#sidebar");
const sidebarToggle     = $("#sidebarToggle");
const sidebarOpenBtn    = $("#sidebarOpenBtn");
const mobileMenuBtn     = $("#mobileMenuBtn");
const sidebarOverlay    = $("#sidebarOverlay");
const mobileSidebarQuery = window.matchMedia("(max-width: 768px)");

// ── Init ──────────────────────────────────────────────────────────────
initApp();

function initApp() {
    conversations = loadConversations();
    if (conversations.length > 0) {
        loadConversation(conversations[0].id);
    } else {
        sessionId = generateId();
        messages = [];
        renderConversationList();
        updateSessionUI();
    }
    checkHealth();
    setInterval(checkHealth, 30_000);
}

// ── Health check ──────────────────────────────────────────────────────
async function checkHealth() {
    try {
        const r = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(5000) });
        if (r.ok) {
            statusDot.className = "status-dot online";
            statusText.textContent = "Server hoạt động";
        } else {
            throw new Error("unhealthy");
        }
    } catch {
        statusDot.className = "status-dot offline";
        statusText.textContent = "Mất kết nối";
    }
}

// ── Storage (localStorage) ────────────────────────────────────────────
function loadConversations() {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (!raw) return [];
        const parsed = JSON.parse(raw);
        if (!Array.isArray(parsed)) return [];
        return parsed
            .filter((c) => c && typeof c.id === "string" && Array.isArray(c.messages))
            .sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0))
            .slice(0, MAX_CONVERSATIONS);
    } catch {
        return [];
    }
}

function saveConversations() {
    try {
        conversations.sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
        if (conversations.length > MAX_CONVERSATIONS) {
            conversations = conversations.slice(0, MAX_CONVERSATIONS);
        }
        localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
    } catch {
        // Ignore quota or storage errors
    }
}

function persistCurrentConversation() {
    if (messages.length === 0) return;

    const firstUserMsg = messages.find((m) => m.role === "user");
    const title = truncateTitle(firstUserMsg ? firstUserMsg.content : "Cuộc trò chuyện", 40);
    const now = Date.now();

    const existing = conversations.find((c) => c.id === sessionId);
    if (existing) {
        existing.title = existing.title || title;
        existing.updatedAt = now;
        existing.messages = messages;
    } else {
        conversations.unshift({
            id: sessionId,
            title,
            updatedAt: now,
            messages,
        });
    }

    saveConversations();
    renderConversationList();
}

function loadConversation(id) {
    const conv = conversations.find((c) => c.id === id);
    if (!conv) return;

    sessionId = conv.id;
    messages = Array.isArray(conv.messages) ? conv.messages : [];
    messagesContainer.innerHTML = "";

    if (messages.length === 0) {
        welcomeScreen.classList.remove("hidden");
    } else {
        welcomeScreen.classList.add("hidden");
        messages.forEach((msg, idx) => {
            const el = createMessageElement(msg, idx);
            messagesContainer.appendChild(el);
        });
        const lastMsg = messages[messages.length - 1];
        if (lastMsg && lastMsg.role === "assistant" && Array.isArray(lastMsg.sources) && lastMsg.sources.length > 0) {
            renderFollowUpChips();
        }
    }

    updateSessionUI();
    renderConversationList();
    scrollToBottom();
}

function deleteConversation(id) {
    if (isLoading) return;
    if (!confirm("Bạn có chắc muốn xóa cuộc trò chuyện này?")) return;

    conversations = conversations.filter((c) => c.id !== id);
    saveConversations();

    fetch(`${API_URL}/session/${encodeURIComponent(id)}`, { method: "DELETE" }).catch(() => {});

    if (id === sessionId) {
        if (conversations.length > 0) {
            loadConversation(conversations[0].id);
        } else {
            startNewDraftConversation();
        }
    } else {
        renderConversationList();
    }
}

function startNewDraftConversation() {
    sessionId = generateId();
    messages = [];
    messagesContainer.innerHTML = "";
    welcomeScreen.classList.remove("hidden");
    updateSessionUI();
    renderConversationList();
}

function renderConversationList() {
    if (!conversationList) return;
    conversationList.innerHTML = "";

    if (conversations.length === 0) {
        const empty = document.createElement("div");
        empty.className = "conversation-empty";
        empty.textContent = "Chưa có cuộc trò chuyện nào";
        conversationList.appendChild(empty);
        return;
    }

    conversations.forEach((conv) => {
        const item = document.createElement("div");
        item.className = "conversation-item" + (conv.id === sessionId ? " active" : "");
        item.dataset.id = conv.id;

        const titleSpan = document.createElement("span");
        titleSpan.className = "conversation-title";
        titleSpan.textContent = conv.title || "Cuộc trò chuyện";
        titleSpan.title = conv.title || "Cuộc trò chuyện";

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "conversation-delete-btn";
        delBtn.title = "Xóa cuộc trò chuyện";
        delBtn.setAttribute("aria-label", "Xóa cuộc trò chuyện");
        delBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>`;

        delBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            deleteConversation(conv.id);
        });

        item.addEventListener("click", () => {
            if (isLoading || conv.id === sessionId) return;
            loadConversation(conv.id);
            if (mobileSidebarQuery.matches) {
                closeMobileSidebar();
            }
        });

        item.appendChild(titleSpan);
        item.appendChild(delBtn);
        conversationList.appendChild(item);
    });
}

// ── Send message (SSE over fetch) ─────────────────────────────────────
async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text || isLoading) return;

    messageInput.value = "";
    messageInput.style.height = "auto";
    charCountEl.textContent = "0";

    await sendQuestion(text);
}

async function sendQuestion(text, options = {}) {
    const cleanText = String(text || "").trim();
    if (!cleanText || isLoading) return;

    const { skipAppendUserMessage = false } = options;

    setLoading(true);
    removeFollowUpChips();
    welcomeScreen.classList.add("hidden");

    if (!skipAppendUserMessage) {
        appendMessage({
            role: "user",
            content: cleanText,
            reformulated: null,
            sources: [],
            time: formatCurrentTime(),
            feedback: null,
        });
    }

    const progressEl = createProgressIndicator();
    messagesContainer.appendChild(progressEl);
    scrollToBottom();

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);

    try {
        const resp = await fetch(`${API_URL}/ask/stream`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
            },
            body: JSON.stringify({ message: cleanText, session_id: sessionId }),
            signal: controller.signal,
        });

        if (!resp.ok) {
            let serverMsg = "";
            try {
                const rawText = await resp.text();
                const parsed = JSON.parse(rawText);
                serverMsg = parsed.message || parsed.detail || "";
            } catch {
                // Ignore JSON parse failure
            }
            progressEl.remove();
            if (resp.status === 422) {
                appendErrorMessage(
                    cleanText,
                    "Câu hỏi không hợp lệ. Vui lòng kiểm tra và thử lại.",
                    serverMsg
                );
            } else {
                appendErrorMessage(
                    cleanText,
                    "Dịch vụ AI đang bận hoặc lỗi tạm thời. Vui lòng thử lại.",
                    serverMsg || `Mã lỗi HTTP ${resp.status}`
                );
            }
            return;
        }

        if (!resp.body) {
            progressEl.remove();
            appendErrorMessage(
                cleanText,
                "Dịch vụ AI đang bận hoặc lỗi tạm thời. Vui lòng thử lại.",
                "Trình duyệt không nhận được luồng phản hồi từ máy chủ."
            );
            return;
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder("utf-8");
        let buffer = "";
        let terminalReceived = false;

        const handleSSEBlock = (block) => {
            if (!block.trim()) return;
            const lines = block.split("\n");
            let eventType = "message";
            const dataLines = [];

            for (const line of lines) {
                if (line.startsWith(":")) continue;
                if (line.startsWith("event:")) {
                    eventType = line.slice(6).trim();
                } else if (line.startsWith("data:")) {
                    const val = line.slice(5);
                    dataLines.push(val.startsWith(" ") ? val.slice(1) : val);
                }
            }

            if (dataLines.length === 0) return;
            const dataStr = dataLines.join("\n");
            let payload;
            try {
                payload = JSON.parse(dataStr);
            } catch {
                return;
            }

            if (eventType === "step") {
                updateProgressStep(progressEl, payload.step, payload.label);
                scrollToBottom();
            } else if (eventType === "result") {
                terminalReceived = true;
                progressEl.remove();

                const answer = payload.answer || "Không có câu trả lời.";
                const reformulated =
                    payload.reformulated_question && payload.reformulated_question !== cleanText
                        ? payload.reformulated_question
                        : null;
                const sources = Array.isArray(payload.sources) ? payload.sources : [];

                appendMessage({
                    role: "assistant",
                    content: answer,
                    reformulated,
                    sources,
                    time: formatCurrentTime(),
                    feedback: null,
                });

                if (sources.length > 0) {
                    renderFollowUpChips();
                }
            } else if (eventType === "error") {
                terminalReceived = true;
                progressEl.remove();
                appendErrorMessage(
                    cleanText,
                    "Dịch vụ AI đang bận hoặc lỗi tạm thời. Vui lòng thử lại.",
                    payload.message || ""
                );
            }
        };

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n").replace(/\r/g, "\n");

            let sepIndex;
            while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
                const block = buffer.slice(0, sepIndex);
                buffer = buffer.slice(sepIndex + 2);
                handleSSEBlock(block);
                if (terminalReceived) break;
            }
            if (terminalReceived) {
                try { await reader.cancel(); } catch {}
                break;
            }
        }

        if (!terminalReceived && buffer.trim()) {
            handleSSEBlock(buffer);
        }

        if (!terminalReceived) {
            progressEl.remove();
            appendErrorMessage(
                cleanText,
                "Dịch vụ AI đang bận hoặc lỗi tạm thời. Vui lòng thử lại.",
                "Kết nối bị gián đoạn trước khi nhận được câu trả lời."
            );
        }
    } catch (err) {
        progressEl.remove();
        if (err && err.name === "AbortError") {
            appendErrorMessage(
                cleanText,
                "Hết thời gian chờ phản hồi. Vui lòng thử lại.",
                "Máy chủ đang xử lý quá lâu."
            );
        } else {
            appendErrorMessage(
                cleanText,
                "Dịch vụ AI đang bận hoặc lỗi tạm thời. Vui lòng thử lại.",
                "Không thể kết nối đến máy chủ. Hãy kiểm tra kết nối mạng."
            );
        }
    } finally {
        clearTimeout(timer);
        setLoading(false);
        scrollToBottom();
    }
}

function setLoading(loading) {
    isLoading = loading;
    messageInput.disabled = loading;
    sendBtn.disabled = loading || !messageInput.value.trim();
    if (newChatBtn) newChatBtn.disabled = loading;
}

// ── Append message to state & DOM ─────────────────────────────────────
function appendMessage(msgObj) {
    messages.push(msgObj);
    const msgIndex = messages.length - 1;
    updateSessionUI();
    persistCurrentConversation();

    const el = createMessageElement(msgObj, msgIndex);
    messagesContainer.appendChild(el);
    scrollToBottom();
}

function createMessageElement(msg, msgIndex) {
    const { role, content, reformulated, sources = [], time, feedback = null } = msg;
    const div = document.createElement("div");
    div.className = `message ${role}`;
    div.dataset.msgIndex = String(msgIndex);

    const avatarText = role === "user" ? "👤" : "⚖️";
    const nameText = role === "user" ? "Bạn" : "Trợ Lý AI";

    const avatarEl = document.createElement("div");
    avatarEl.className = "message-avatar";
    avatarEl.textContent = avatarText;

    const bodyEl = document.createElement("div");
    bodyEl.className = "message-body";

    const headerEl = document.createElement("div");
    headerEl.className = "message-header";
    headerEl.innerHTML = `
        <span class="message-name">${nameText}</span>
        <span class="message-time">${escapeHTML(time || "")}</span>
    `;

    const contentEl = document.createElement("div");
    contentEl.className = "message-content";
    if (role === "assistant") {
        contentEl.innerHTML = renderMarkdown(content);
    } else {
        contentEl.textContent = content;
    }

    bodyEl.appendChild(headerEl);
    bodyEl.appendChild(contentEl);

    if (reformulated) {
        const refEl = document.createElement("div");
        refEl.className = "message-reformulated";
        refEl.innerHTML = `🔄 Bot hiểu: <em>${escapeHTML(reformulated)}</em>`;
        bodyEl.appendChild(refEl);
    }

    if (role === "assistant") {
        if (Array.isArray(sources) && sources.length > 0) {
            bodyEl.appendChild(createSourcesPanel(sources));
        }
        bodyEl.appendChild(createMessageActions(msg, msgIndex, feedback));
    }

    div.appendChild(avatarEl);
    div.appendChild(bodyEl);
    return div;
}

// ── Citations / Sources Panel ─────────────────────────────────────────
function createSourcesPanel(sources) {
    const panel = document.createElement("div");
    panel.className = "sources-panel";

    const label = document.createElement("div");
    label.className = "sources-label";
    label.textContent = "Nguồn trích dẫn";
    panel.appendChild(label);

    const chipsRow = document.createElement("div");
    chipsRow.className = "sources-chips";

    const detailBox = document.createElement("div");
    detailBox.className = "source-detail-box hidden";

    let activeIndex = -1;

    sources.forEach((src, idx) => {
        const readableName = formatSourceName(src.file);
        const excerpts = Array.isArray(src.excerpts) ? src.excerpts : [];
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "source-chip";
        chip.innerHTML = `
            <span class="source-chip-icon">📄</span>
            <span class="source-chip-name">${escapeHTML(readableName)}</span>
            <span class="source-chip-count">${excerpts.length}</span>
        `;

        chip.addEventListener("click", () => {
            const allChips = chipsRow.querySelectorAll(".source-chip");
            if (activeIndex === idx) {
                activeIndex = -1;
                chip.classList.remove("active");
                detailBox.classList.add("hidden");
                detailBox.innerHTML = "";
                return;
            }

            activeIndex = idx;
            allChips.forEach((c, i) => c.classList.toggle("active", i === idx));

            const cleanUrl = safeUrl(src.url);
            const openLinkHTML = cleanUrl
                ? `<a class="source-open-link" href="${escapeHTML(cleanUrl)}" target="_blank" rel="noopener noreferrer">Mở văn bản ↗</a>`
                : "";

            const excerptsHTML = excerpts.length > 0
                ? excerpts.map((ex) => `<div class="source-excerpt">${escapeHTML(String(ex))}</div>`).join("")
                : `<div class="source-excerpt source-excerpt-empty">Không có đoạn trích hiển thị.</div>`;

            detailBox.innerHTML = `
                <div class="source-detail-header">
                    <span class="source-detail-title">${escapeHTML(readableName)}</span>
                    ${openLinkHTML}
                </div>
                <div class="source-excerpts-list">${excerptsHTML}</div>
            `;
            detailBox.classList.remove("hidden");
            scrollToBottom();
        });

        chipsRow.appendChild(chip);
    });

    panel.appendChild(chipsRow);
    panel.appendChild(detailBox);
    return panel;
}

// ── Message Actions (Copy, Retry, Feedback) ───────────────────────────
function createMessageActions(msg, msgIndex, initialFeedback) {
    const actionsEl = document.createElement("div");
    actionsEl.className = "message-actions";

    // Copy button
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "action-btn copy-btn";
    copyBtn.innerHTML = `<span>📋</span><span>Sao chép</span>`;
    let copyTimer = null;
    copyBtn.addEventListener("click", async () => {
        const ok = await copyToClipboard(msg.content || "");
        if (ok) {
            copyBtn.classList.add("copied");
            copyBtn.innerHTML = `<span>✓</span><span>Đã chép</span>`;
            clearTimeout(copyTimer);
            copyTimer = setTimeout(() => {
                copyBtn.classList.remove("copied");
                copyBtn.innerHTML = `<span>📋</span><span>Sao chép</span>`;
            }, 1500);
        }
    });

    // Re-ask button
    const reaskBtn = document.createElement("button");
    reaskBtn.type = "button";
    reaskBtn.className = "action-btn reask-btn";
    reaskBtn.innerHTML = `<span>↻</span><span>Hỏi lại</span>`;
    reaskBtn.addEventListener("click", () => {
        if (isLoading) return;
        const question = getQuestionForMessage(msgIndex);
        if (question) {
            sendQuestion(question);
        }
    });

    // Feedback buttons
    const upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "action-btn feedback-btn" + (initialFeedback === "up" ? " active" : "");
    upBtn.dataset.rating = "up";
    upBtn.title = "Hữu ích";
    upBtn.setAttribute("aria-label", "Đánh giá hữu ích");
    upBtn.textContent = "👍";

    const downBtn = document.createElement("button");
    downBtn.type = "button";
    downBtn.className = "action-btn feedback-btn" + (initialFeedback === "down" ? " active" : "");
    downBtn.dataset.rating = "down";
    downBtn.title = "Chưa hữu ích";
    downBtn.setAttribute("aria-label", "Đánh giá chưa hữu ích");
    downBtn.textContent = "👎";

    const handleFeedback = (rating) => {
        if (messages[msgIndex]) {
            messages[msgIndex].feedback = rating;
            persistCurrentConversation();
        }
        upBtn.classList.toggle("active", rating === "up");
        downBtn.classList.toggle("active", rating === "down");

        const question = getQuestionForMessage(msgIndex);
        fetch(`${API_URL}/feedback`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                session_id: sessionId,
                question,
                answer: msg.content || "",
                rating,
            }),
        }).catch(() => {});
    };

    upBtn.addEventListener("click", () => handleFeedback("up"));
    downBtn.addEventListener("click", () => handleFeedback("down"));

    actionsEl.appendChild(copyBtn);
    actionsEl.appendChild(reaskBtn);
    actionsEl.appendChild(upBtn);
    actionsEl.appendChild(downBtn);
    return actionsEl;
}

function getQuestionForMessage(msgIndex) {
    for (let i = msgIndex - 1; i >= 0; i--) {
        if (messages[i] && messages[i].role === "user") {
            return messages[i].content;
        }
    }
    return "";
}

// ── Friendly Error Bubble + Retry ─────────────────────────────────────
function appendErrorMessage(questionText, friendlyText, serverMessage) {
    const div = document.createElement("div");
    div.className = "message assistant message-error";

    const detailHTML =
        serverMessage && serverMessage !== friendlyText
            ? `<div class="error-detail">${escapeHTML(serverMessage)}</div>`
            : "";

    div.innerHTML = `
        <div class="message-avatar">⚠️</div>
        <div class="message-body">
            <div class="message-header">
                <span class="message-name">Trợ Lý AI</span>
                <span class="message-time">${escapeHTML(formatCurrentTime())}</span>
            </div>
            <div class="message-content error-content">
                <div class="error-title">${escapeHTML(friendlyText)}</div>
                ${detailHTML}
                <button type="button" class="retry-btn">↻ Thử lại</button>
            </div>
        </div>
    `;

    const retryBtn = div.querySelector(".retry-btn");
    retryBtn.addEventListener("click", () => {
        if (isLoading) return;
        div.remove();
        sendQuestion(questionText, { skipAppendUserMessage: true });
    });

    messagesContainer.appendChild(div);
    scrollToBottom();
}

// ── Step Progress & Typing Indicator ──────────────────────────────────
function createProgressIndicator() {
    const div = document.createElement("div");
    div.className = "message assistant";
    div.id = "progressIndicator";
    div.innerHTML = `
        <div class="message-avatar">⚖️</div>
        <div class="message-body">
            <div class="message-header">
                <span class="message-name">Trợ Lý AI</span>
                <span class="message-time">đang xử lý...</span>
            </div>
            <div class="progress-box">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
                <div class="step-progress hidden"></div>
            </div>
        </div>
    `;
    return div;
}

function updateProgressStep(progressEl, stepKey, label) {
    const typingEl = progressEl.querySelector(".typing-indicator");
    const stepList = progressEl.querySelector(".step-progress");
    if (!stepList) return;

    if (typingEl) typingEl.classList.add("hidden");
    stepList.classList.remove("hidden");

    const safeLabel = String(label || stepKey || "Đang xử lý...");
    const existing = stepKey
        ? Array.from(stepList.children).find((el) => el.dataset.step === stepKey)
        : null;

    if (existing) {
        const labelEl = existing.querySelector(".step-label");
        if (labelEl) labelEl.textContent = safeLabel;
        return;
    }

    // Mark previous active steps as done
    stepList.querySelectorAll(".step-item.active").forEach((item) => {
        item.classList.remove("active");
        item.classList.add("done");
        const icon = item.querySelector(".step-icon");
        if (icon) icon.innerHTML = "✓";
    });

    const item = document.createElement("div");
    item.className = "step-item active";
    if (stepKey) item.dataset.step = stepKey;
    item.innerHTML = `
        <span class="step-icon"><span class="step-spinner"></span></span>
        <span class="step-label">${escapeHTML(safeLabel)}</span>
    `;
    stepList.appendChild(item);
}

// ── Follow-up Suggestion Chips ────────────────────────────────────────
function renderFollowUpChips() {
    removeFollowUpChips();
    const container = document.createElement("div");
    container.className = "follow-up-container";
    container.id = "followUpContainer";

    FOLLOW_UP_QUESTIONS.forEach((q) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "follow-up-chip";
        btn.textContent = q;
        btn.addEventListener("click", () => {
            if (isLoading) return;
            sendQuestion(q);
        });
        container.appendChild(btn);
    });

    messagesContainer.appendChild(container);
    scrollToBottom();
}

function removeFollowUpChips() {
    const existing = document.getElementById("followUpContainer");
    if (existing) existing.remove();
}

// ── New chat ──────────────────────────────────────────────────────────
function newChat() {
    if (isLoading) return;
    startNewDraftConversation();
    if (mobileSidebarQuery.matches) {
        closeMobileSidebar();
    }
}

// ── Helpers ───────────────────────────────────────────────────────────
function generateId() {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
        return crypto.randomUUID();
    }
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        const v = c === "x" ? r : (r & 0x3) | 0x8;
        return v.toString(16);
    });
}

function formatCurrentTime() {
    return new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
}

function truncateTitle(str, maxLen) {
    const clean = String(str || "").replace(/\s+/g, " ").trim();
    if (clean.length <= maxLen) return clean;
    return clean.slice(0, maxLen).trimEnd() + "…";
}

function formatSourceName(filename) {
    const name = String(filename || "").replace(/\.pdf$/i, "").replace(/_/g, " ").trim();
    return name || "Văn bản pháp luật";
}

function safeUrl(url) {
    if (typeof url !== "string") return "";
    const trimmed = url.trim();
    if (trimmed.startsWith("/") && !trimmed.startsWith("//")) return trimmed;
    if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) return trimmed;
    return "";
}

function updateSessionUI() {
    sessionIdEl.textContent = sessionId.slice(0, 8) + "...";
    messageCountEl.textContent = messages.length;
}

function scrollToBottom() {
    requestAnimationFrame(() => {
        chatArea.scrollTop = chatArea.scrollHeight;
    });
}

function escapeHTML(str) {
    const d = document.createElement("div");
    d.textContent = String(str ?? "");
    return d.innerHTML;
}

function renderMarkdown(text) {
    const raw = String(text ?? "");
    if (typeof window.marked !== "undefined" && typeof window.DOMPurify !== "undefined") {
        const html = window.marked.parse(raw, { breaks: true, gfm: true });
        return window.DOMPurify.sanitize(html, { USE_PROFILES: { html: true } });
    }
    return escapeHTML(raw).replace(/\n/g, "<br>");
}

async function copyToClipboard(text) {
    try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(text);
            return true;
        }
    } catch {
        // Fallback below
    }
    try {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        const ok = document.execCommand("copy");
        document.body.removeChild(ta);
        return ok;
    } catch {
        return false;
    }
}

// ── Auto-resize textarea ──────────────────────────────────────────────
messageInput.addEventListener("input", () => {
    messageInput.style.height = "auto";
    messageInput.style.height = Math.min(messageInput.scrollHeight, 150) + "px";
    charCountEl.textContent = messageInput.value.length;
    sendBtn.disabled = !messageInput.value.trim() || isLoading;
});

messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        sendMessage();
    }
});

// ── Button clicks ─────────────────────────────────────────────────────
sendBtn.addEventListener("click", sendMessage);
newChatBtn.addEventListener("click", newChat);

// ── Sidebar toggle (desktop) ──────────────────────────────────────────
function closeMobileSidebar() {
    sidebar.classList.remove("open");
    sidebarOverlay.classList.remove("active");
}

function toggleSidebar(forceOpen) {
    if (mobileSidebarQuery.matches) {
        if (forceOpen) {
            sidebar.classList.add("open");
            sidebarOverlay.classList.add("active");
        } else {
            closeMobileSidebar();
        }
        return;
    }

    const isCollapsed = sidebar.classList.contains("collapsed");
    const shouldOpen = forceOpen !== undefined ? forceOpen : isCollapsed;
    if (shouldOpen) {
        sidebar.classList.remove("collapsed");
        sidebarOpenBtn.classList.remove("visible");
    } else {
        sidebar.classList.add("collapsed");
        sidebarOpenBtn.classList.add("visible");
    }
}

sidebarToggle.addEventListener("click", () => toggleSidebar());
sidebarOpenBtn.addEventListener("click", () => toggleSidebar(true));

// ── Sidebar toggle (mobile) ───────────────────────────────────────────
mobileMenuBtn.addEventListener("click", () => toggleSidebar(true));
sidebarOverlay.addEventListener("click", closeMobileSidebar);

mobileSidebarQuery.addEventListener("change", () => {
    closeMobileSidebar();
    if (mobileSidebarQuery.matches) {
        sidebarOpenBtn.classList.remove("visible");
    } else if (sidebar.classList.contains("collapsed")) {
        sidebarOpenBtn.classList.add("visible");
    }
});
