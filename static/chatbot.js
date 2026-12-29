/* SpendCraft Assistant: shared chatbot behaviour for all four pages. */
(() => {
    "use strict";

    const SESSION_KEY = "spendcraft_chat_session_id";
    const elements = {
        launcher: document.getElementById("chat-launch"),
        panel: document.getElementById("chat-panel"),
        close: document.getElementById("chat-close"),
        newChat: document.getElementById("chat-new"),
        messages: document.getElementById("chat-messages"),
        form: document.getElementById("chat-form"),
        input: document.getElementById("chat-input"),
        send: document.getElementById("chat-send"),
        status: document.getElementById("chat-status")
    };

    // Stop safely if a page does not contain the expected chatbot markup.
    if (Object.values(elements).some(element => !element)) return;

    let sending = false;
    let historyLoadedFor = null;

    function getSessionId() {
        let sessionId = localStorage.getItem(SESSION_KEY);
        if (!sessionId) {
            sessionId = (window.crypto && crypto.randomUUID)
                ? crypto.randomUUID()
                : `spendcraft-${Date.now()}-${Math.random().toString(16).slice(2)}`;
            localStorage.setItem(SESSION_KEY, sessionId);
        }
        return sessionId;
    }

    function scrollToLatest() {
        elements.messages.scrollTop = elements.messages.scrollHeight;
    }

    // Render all chatbot content as text, never as backend-provided HTML.
    function addMessage(role, content, extraClass = "") {
        const message = document.createElement("div");
        message.className = `chat-message ${role} ${extraClass}`.trim();
        const bubble = document.createElement("div");
        bubble.className = "chat-bubble";
        bubble.textContent = typeof content === "string" ? content : JSON.stringify(content);
        message.appendChild(bubble);
        elements.messages.appendChild(message);
        scrollToLatest();
        return message;
    }

    function setStatus(message = "", isError = false) {
        elements.status.textContent = message;
        elements.status.hidden = !message;
        elements.status.classList.toggle("error", isError);
    }

    function setSending(value) {
        sending = value;
        elements.send.disabled = value;
        elements.input.disabled = value;
        elements.send.textContent = value ? "Sending…" : "Send";
    }

    async function loadHistory(force = false) {
        const sessionId = getSessionId();
        if (!force && historyLoadedFor === sessionId) return;
        elements.messages.replaceChildren();
        setStatus("Loading conversation…");
        try {
            const response = await fetch(`/api/chat/history?session_id=${encodeURIComponent(sessionId)}`);
            const data = await response.json();
            if (!response.ok || data.status !== "success") {
                throw new Error(data.message || "Unable to load conversation history.");
            }
            (data.messages || []).forEach(item => addMessage(item.role, item.content));
            historyLoadedFor = sessionId;
            setStatus("");
            if (!elements.messages.children.length) {
                addMessage("assistant", "Hi! I'm your SpendCraft assistant. How can I help with your finances?");
            }
        } catch (error) {
            setStatus(error.message || "Unable to load conversation history.", true);
            historyLoadedFor = sessionId;
        }
    }

    async function sendMessage() {
        const message = elements.input.value.trim();
        if (!message || sending) return;

        addMessage("user", message);
        elements.input.value = "";
        setStatus("");
        setSending(true);
        const loadingMessage = addMessage("assistant", "Thinking…", "loading");

        try {
            const response = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message, session_id: getSessionId() })
            });
            const data = await response.json();
            if (!response.ok || data.status !== "success") {
                throw new Error(data.message || "The assistant could not process your message.");
            }

            // Keep the backend-issued ID if it ever differs from the stored one.
            if (data.session_id) localStorage.setItem(SESSION_KEY, data.session_id);
            loadingMessage.remove();
            addMessage("assistant", typeof data.response === "string"
                ? data.response
                : JSON.stringify(data.response ?? "I couldn't generate a response."));
            historyLoadedFor = getSessionId();
        } catch (error) {
            loadingMessage.remove();
            addMessage("error", error.message || "Network error. Please try again.");
        } finally {
            setSending(false);
            elements.input.focus();
        }
    }

    elements.launcher.addEventListener("click", async () => {
        elements.panel.classList.add("open");
        elements.panel.setAttribute("aria-hidden", "false");
        await loadHistory();
        elements.input.focus();
    });

    elements.close.addEventListener("click", () => {
        elements.panel.classList.remove("open");
        elements.panel.setAttribute("aria-hidden", "true");
        // Closing the popup deliberately does not clear the conversation session.
    });

    elements.form.addEventListener("submit", event => {
        event.preventDefault();
        sendMessage();
    });

    elements.newChat.addEventListener("click", async () => {
        if (sending) return;
        const newSessionId = (window.crypto && crypto.randomUUID)
            ? crypto.randomUUID()
            : `spendcraft-${Date.now()}-${Math.random().toString(16).slice(2)}`;
        localStorage.setItem(SESSION_KEY, newSessionId);
        historyLoadedFor = null;
        elements.messages.replaceChildren();
        setStatus("");
        addMessage("assistant", "New conversation started. What would you like to know?");
        historyLoadedFor = newSessionId;
        elements.input.focus();
    });
})();
