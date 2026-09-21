// ── Config ────────────────────────────────────────────────────────────
const API_URL = window.location.origin;
const REQUEST_TIMEOUT = 120_000;

// ── State ─────────────────────────────────────────────────────────────
let sessionId = crypto.randomUUID();
let messages = [];
let isLoading = false;

// ── DOM refs ──────────────────────────────────────────────────────────
const $ = (sel) => document.querySelector(sel);
const chatArea        = $("#chatArea");
const welcomeScreen   = $("#welcomeScreen");
const messagesContainer = $("#messagesContainer");
const messageInput    = $("#messageInput");
const sendBtn         = $("#sendBtn");
const newChatBtn      = $("#newChatBtn");
const sessionIdEl     = $("#sessionId");
const messageCountEl  = $("#messageCount");
const charCountEl     = $("#charCount");
const statusDot       = $(".status-dot");
const statusText      = $(".status-indicator span");
const sidebar         = $("#sidebar");
const sidebarToggle   = $("#sidebarToggle");
const sidebarOpenBtn  = $("#sidebarOpenBtn");
const mobileMenuBtn   = $("#mobileMenuBtn");
const sidebarOverlay  = $("#sidebarOverlay");
const mobileSidebarQuery = window.matchMedia("(max-width: 768px)");

// ── Init ──────────────────────────────────────────────────────────────
updateSessionUI();
checkHealth();
setInterval(checkHealth, 30_000);

// ── Health check ──────────────────────────────────────────────────────
async function checkHealth() {
    try {
        const r = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(5000) });
        if (r.ok) {
            statusDot.className = "status-dot online";
            statusText.textContent = "Server hoạt động";
        } else throw 0;
    } catch {
        statusDot.className = "status-dot offline";
        statusText.textContent = "Mất kết nối";
    }
}

// ── Send message ──────────────────────────────────────────────────────
async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text || isLoading) return;

    isLoading = true;
    sendBtn.disabled = true;
    messageInput.value = "";
    messageInput.style.height = "auto";
    charCountEl.textContent = "0";

    // Hide welcome, show user msg
    welcomeScreen.classList.add("hidden");
    appendMessage("user", text);

    // Show typing indicator
    const typingEl = createTypingIndicator();
    messagesContainer.appendChild(typingEl);
    scrollToBottom();

    try {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);

        const resp = await fetch(`${API_URL}/ask`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text, session_id: sessionId }),
            signal: controller.signal,
        });
        clearTimeout(timer);

        typingEl.remove();

        if (resp.ok) {
            const data = await resp.json();
            const answer = data.answer || "Không có câu trả lời.";
            const reformulated = data.reformulated_question || text;
            appendMessage("assistant", answer, reformulated !== text ? reformulated : null);
        } else if (resp.status === 422) {
            appendMessage("assistant", "❌ Câu hỏi không hợp lệ. Vui lòng nhập lại.");
        } else {
            const d = await resp.json().catch(() => ({}));
            appendMessage("assistant", `❌ Lỗi API (${resp.status}): ${d.detail || "Lỗi không xác định"}`);
        }
    } catch (err) {
        typingEl.remove();
        if (err.name === "AbortError") {
            appendMessage("assistant", "⏱️ Hết thời gian chờ. Server đang xử lý quá lâu.");
        } else {
            appendMessage("assistant", "🔌 Không thể kết nối đến Server AI. Hãy kiểm tra server đang chạy.");
        }
    } finally {
        isLoading = false;
        sendBtn.disabled = !messageInput.value.trim();
        scrollToBottom();
    }
}

// ── Append message to DOM ─────────────────────────────────────────────
function appendMessage(role, content, reformulated) {
    const now = new Date();
    const time = now.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });

    messages.push({ role, content, reformulated, time });
    updateSessionUI();

    const div = document.createElement("div");
    div.className = `message ${role}`;

    const avatarText = role === "user" ? "👤" : "⚖️";
    const nameText   = role === "user" ? "Bạn" : "Trợ Lý AI";

    let reformulatedHTML = "";
    if (reformulated) {
        reformulatedHTML = `<div class="message-reformulated">🔄 Bot hiểu: <em>${escapeHTML(reformulated)}</em></div>`;
    }

    div.innerHTML = `
        <div class="message-avatar">${avatarText}</div>
        <div class="message-body">
            <div class="message-header">
                <span class="message-name">${nameText}</span>
                <span class="message-time">${time}</span>
            </div>
            <div class="message-content">${role === "assistant" ? renderMarkdown(content) : escapeHTML(content)}</div>
            ${reformulatedHTML}
        </div>`;

    messagesContainer.appendChild(div);
    scrollToBottom();
}

// ── Typing indicator ──────────────────────────────────────────────────
function createTypingIndicator() {
    const div = document.createElement("div");
    div.className = "message assistant";
    div.id = "typingIndicator";
    div.innerHTML = `
        <div class="message-avatar">⚖️</div>
        <div class="message-body">
            <div class="message-header">
                <span class="message-name">Trợ Lý AI</span>
                <span class="message-time">đang suy luận...</span>
            </div>
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        </div>`;
    return div;
}

// ── New chat ──────────────────────────────────────────────────────────
async function newChat() {
    try { await fetch(`${API_URL}/session/${sessionId}`, { method: "DELETE" }); } catch {}
    sessionId = crypto.randomUUID();
    messages = [];
    messagesContainer.innerHTML = "";
    welcomeScreen.classList.remove("hidden");
    updateSessionUI();
}

// ── Helpers ───────────────────────────────────────────────────────────
function updateSessionUI() {
    sessionIdEl.textContent = sessionId.slice(0, 8) + "...";
    messageCountEl.textContent = messages.length;
}

function scrollToBottom() {
    requestAnimationFrame(() => chatArea.scrollTop = chatArea.scrollHeight);
}

function escapeHTML(str) {
    const d = document.createElement("div");
    d.textContent = str;
    return d.innerHTML;
}

// Simple markdown renderer
function renderMarkdown(text) {
    let s = escapeHTML(text);
    // code blocks
    s = s.replace(/```([\s\S]*?)```/g, "<pre><code>$1</code></pre>");
    // inline code
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    // bold
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    // italic
    s = s.replace(/\*(.+?)\*/g, "<em>$1</em>");
    // headers
    s = s.replace(/^### (.+)$/gm, "<h3>$1</h3>");
    s = s.replace(/^## (.+)$/gm, "<h2>$1</h2>");
    s = s.replace(/^# (.+)$/gm, "<h1>$1</h1>");
    // blockquote
    s = s.replace(/^&gt; (.+)$/gm, "<blockquote>$1</blockquote>");
    // unordered list
    s = s.replace(/^- (.+)$/gm, "<li>$1</li>");
    s = s.replace(/(<li>.*<\/li>)/gs, "<ul>$1</ul>");
    // line breaks
    s = s.replace(/\n/g, "<br>");
    // cleanup double-br inside blocks
    s = s.replace(/<\/h([1-3])><br>/g, "</h$1>");
    s = s.replace(/<\/li><br>/g, "</li>");
    s = s.replace(/<\/ul><br>/g, "</ul>");
    s = s.replace(/<\/blockquote><br>/g, "</blockquote>");
    s = s.replace(/<\/pre><br>/g, "</pre>");
    return s;
}

// ── Auto-resize textarea ──────────────────────────────────────────────
messageInput.addEventListener("input", () => {
    messageInput.style.height = "auto";
    messageInput.style.height = Math.min(messageInput.scrollHeight, 150) + "px";
    charCountEl.textContent = messageInput.value.length;
    sendBtn.disabled = !messageInput.value.trim() || isLoading;
});

messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// ── Button clicks ─────────────────────────────────────────────────────
sendBtn.addEventListener("click", sendMessage);
newChatBtn.addEventListener("click", newChat);

// Suggestion cards
document.querySelectorAll(".suggestion-card").forEach((card) => {
    card.addEventListener("click", () => {
        messageInput.value = card.dataset.question;
        messageInput.dispatchEvent(new Event("input"));
        sendMessage();
    });
});

// ── Sidebar toggle (desktop) ───────────────────────────────────────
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
    const shouldOpen  = forceOpen !== undefined ? forceOpen : isCollapsed;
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

// ── Sidebar toggle (mobile) ───────────────────────────────────────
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
