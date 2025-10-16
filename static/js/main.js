document.addEventListener('DOMContentLoaded', () => {
    const mobileMenuBtn = document.getElementById("mobileMenuBtn");
    const mobileMenu = document.getElementById("mobileMenu");
    if (mobileMenuBtn) {
        mobileMenuBtn.addEventListener("click", () => {
            mobileMenu.classList.toggle("open");
        });
    }

    const modeToggle = document.getElementById("modeToggle");
    const modeToggleMobile = document.getElementById("modeToggleMobile");
    const body = document.body;

    function toggleMode() {
        body.classList.toggle("dark");
        const isDark = body.classList.contains("dark");
        const moonIcon = '<i class="fas fa-moon"></i><span> Mode</span>';
        const sunIcon = '<i class="fas fa-sun"></i><span> Mode</span>';
        if (modeToggle) modeToggle.innerHTML = isDark ? sunIcon : moonIcon;
        if (modeToggleMobile) modeToggleMobile.innerHTML = isDark ? sunIcon : moonIcon;
    }

    if (modeToggle) modeToggle.addEventListener("click", toggleMode);
    if (modeToggleMobile) modeToggleMobile.addEventListener("click", toggleMode);

    const chatbotToggle = document.getElementById("chatbotToggle");
    const chatbotToggleMobile = document.getElementById("chatbotToggleMobile");
    const chatbotModal = document.getElementById("chatbotModal");
    const closeChatbotModal = document.getElementById("closeChatbotModal");

    if (chatbotToggle) {
        chatbotToggle.addEventListener("click", (e) => {
            e.preventDefault();
            chatbotModal.classList.add("open");
            setTimeout(() => chatInputField.focus(), 100);
        });
    }

    if (chatbotToggleMobile) {
        chatbotToggleMobile.addEventListener("click", (e) => {
            e.preventDefault();
            chatbotModal.classList.add("open");
            setTimeout(() => chatInputField.focus(), 100);
        });
    }

    if (closeChatbotModal) {
        closeChatbotModal.addEventListener("click", () => {
            chatbotModal.classList.remove("open");
        });
    }

    if (chatbotModal) {
        chatbotModal.addEventListener("click", (e) => {
            if (e.target === chatbotModal) {
                chatbotModal.classList.remove("open");
            }
        });
    }

    const chatInputField = document.getElementById('chatInputField');
    const chatContent = document.getElementById('chatContent');

    if (chatInputField && chatContent) {
        chatInputField.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey && chatInputField.value.trim() !== '') {
                e.preventDefault();
                const userMsg = document.createElement('p');
                userMsg.className = 'user-message';
                userMsg.textContent = chatInputField.value;
                chatContent.appendChild(userMsg);
                const message = chatInputField.value;
                chatInputField.value = '';
                chatContent.scrollTop = chatContent.scrollHeight;

                const typingMsg = document.createElement('p');
                typingMsg.className = 'bot-message typing';
                typingMsg.textContent = 'Bot is typing...';
                chatContent.appendChild(typingMsg);
                chatContent.scrollTop = chatContent.scrollHeight;

                fetch('/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ message: message })
                })
                    .then(response => {
                        if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
                        return response.json();
                    })
                    .then(data => {
                        typingMsg.remove();
                        const botMsg = document.createElement('p');
                        botMsg.className = 'bot-message';
                        botMsg.textContent = data.response || 'No response received.';
                        chatContent.appendChild(botMsg);
                        chatContent.scrollTop = chatContent.scrollHeight;
                    })
                    .catch(error => {
                        typingMsg.remove();
                        const botMsg = document.createElement('p');
                        botMsg.className = 'bot-message';
                        botMsg.textContent = 'Error occurred! Please try again.';
                        chatContent.appendChild(botMsg);
                        chatContent.scrollTop = chatContent.scrollHeight;
                    });
            }
        });
    }

    window.addEventListener("scroll", () => {
        const navbar = document.getElementById("navbar");
        if (window.scrollY > 50) {
            navbar.style.boxShadow = "0 2px 6px rgba(0, 0, 0, 0.5)";
        } else {
            navbar.style.boxShadow = "none";
        }
    });
});
