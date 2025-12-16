document.addEventListener('DOMContentLoaded', () => {
    // Mobile Menu Functionality
    const mobileMenuBtn = document.getElementById("mobileMenuBtn");
    const mobileMenuClose = document.getElementById("mobileMenuClose");
    const mobileMenu = document.getElementById("mobileMenu");
    const body = document.body;
    
    function openMobileMenu() {
        if (mobileMenu) {
            mobileMenu.classList.add("open");
            body.style.overflow = 'hidden';
            if (mobileMenuBtn) {
                mobileMenuBtn.setAttribute('aria-expanded', 'true');
            }
        }
    }
    
    function closeMobileMenu() {
        if (mobileMenu) {
            mobileMenu.classList.remove("open");
            body.style.overflow = '';
            if (mobileMenuBtn) {
                mobileMenuBtn.setAttribute('aria-expanded', 'false');
            }
        }
    }
    
    if (mobileMenuBtn) {
        mobileMenuBtn.addEventListener("click", openMobileMenu);
    }
    
    if (mobileMenuClose) {
        mobileMenuClose.addEventListener("click", closeMobileMenu);
    }
    
    // Close mobile menu when clicking outside
    if (mobileMenu) {
        mobileMenu.addEventListener("click", (e) => {
            if (e.target === mobileMenu) {
                closeMobileMenu();
            }
        });
        
        // Close mobile menu when clicking on a link
        const mobileMenuLinks = mobileMenu.querySelectorAll('nav a');
        mobileMenuLinks.forEach(link => {
            link.addEventListener('click', closeMobileMenu);
        });
    }
    
    // Close mobile menu on ESC key
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && mobileMenu && mobileMenu.classList.contains('open')) {
            closeMobileMenu();
        }
        });

    // Dark Mode Toggle - Fixed
    const modeToggle = document.getElementById("modeToggle");
    const modeToggleMobile = document.getElementById("modeToggleMobile");

    function toggleMode() {
        const body = document.body;
        body.classList.toggle("dark");
        const isDark = body.classList.contains("dark");
        
        // Save preference to localStorage
        localStorage.setItem('darkMode', isDark);
        
        // Update desktop button
        if (modeToggle) {
            const icon = modeToggle.querySelector('i');
            const span = modeToggle.querySelector('span');
            if (icon) {
                icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';
            }
            if (span) {
                span.textContent = isDark ? ' Light' : ' Dark';
            }
        }
        
        // Update mobile button
        if (modeToggleMobile) {
            const icon = modeToggleMobile.querySelector('i');
            const span = modeToggleMobile.querySelector('span');
            if (icon) {
                icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';
            }
            if (span) {
                span.textContent = isDark ? ' Light Mode' : ' Dark Mode';
            }
        }
    }

    // Initialize dark mode from localStorage
    function initDarkMode() {
        const savedMode = localStorage.getItem('darkMode');
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        const shouldBeDark = savedMode === 'true' || (savedMode === null && prefersDark);
        
        if (shouldBeDark) {
            document.body.classList.add('dark');
        }
        
        // Update button states
        const isDark = document.body.classList.contains('dark');
        if (modeToggle) {
            const icon = modeToggle.querySelector('i');
            const span = modeToggle.querySelector('span');
            if (icon) {
                icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';
            }
            if (span) {
                span.textContent = isDark ? ' Light' : ' Dark';
            }
        }
        if (modeToggleMobile) {
            const icon = modeToggleMobile.querySelector('i');
            const span = modeToggleMobile.querySelector('span');
            if (icon) {
                icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';
            }
            if (span) {
                span.textContent = isDark ? ' Light Mode' : ' Dark Mode';
    }
        }
    }

    // Initialize on page load
    initDarkMode();

    // Add event listeners
    if (modeToggle) {
        modeToggle.addEventListener("click", toggleMode);
    }
    if (modeToggleMobile) {
        modeToggleMobile.addEventListener("click", toggleMode);
    }

    // Chatbot Modal - Get all elements first
    const chatbotToggle = document.getElementById("chatbotToggle");
    const chatbotToggleMobile = document.getElementById("chatbotToggleMobile");
    const chatbotModal = document.getElementById("chatbotModal");
    const closeChatbotModal = document.getElementById("closeChatbotModal");
    const chatInputField = document.getElementById('chatInputField');
    const chatContent = document.getElementById('chatContent');

    // Chatbot Toggle Handlers
    function openChatbot() {
        if (chatbotModal) {
            chatbotModal.classList.add("open");
            // Focus input after modal opens
            setTimeout(() => {
                if (chatInputField) {
                    chatInputField.focus();
                }
            }, 100);
        }
    }

    if (chatbotToggle) {
        chatbotToggle.addEventListener("click", (e) => {
            e.preventDefault();
            openChatbot();
        });
    }

    if (chatbotToggleMobile) {
        chatbotToggleMobile.addEventListener("click", (e) => {
            e.preventDefault();
            closeMobileMenu();
            setTimeout(() => {
                openChatbot();
            }, 300);
        });
    }

    if (closeChatbotModal) {
        closeChatbotModal.addEventListener("click", () => {
            if (chatbotModal) {
            chatbotModal.classList.remove("open");
            }
        });
    }

    if (chatbotModal) {
        // Prevent clicks inside modal content from closing the modal
        // Allow all clicks inside the modal to work normally
        const chatbotModalContent = chatbotModal.querySelector('.modal-content');
        if (chatbotModalContent) {
            chatbotModalContent.addEventListener("click", (e) => {
                // Stop propagation to prevent any backdrop clicks from closing the modal
                // This ensures the modal only closes via the close button
                e.stopPropagation();
            });
        }
    }

    // Function to fix spacing in text (post-processing)
    function fixTextSpacing(text) {
        if (!text) return text;
        
        // Fix spacing after punctuation followed by uppercase (handles "news!Ifound" -> "news! I found")
        text = text.replace(/([!?.])([A-Z])/g, '$1 $2');
        
        // Fix spacing between lowercase and uppercase (handles "Greatnews" -> "Great news")
        text = text.replace(/([a-z])([A-Z])/g, '$1 $2');
        
        // Fix spacing between numbers and letters
        text = text.replace(/([0-9])([A-Za-z])/g, '$1 $2');
        text = text.replace(/([A-Za-z])([0-9])/g, '$1 $2');
        
        // Fix spacing around colons
        text = text.replace(/(:)([A-Za-z0-9$])/g, '$1 $2');
        
        // Fix spacing around dollar signs (but keep $30 as is)
        text = text.replace(/([a-zA-Z])(\$)/g, '$1 $2');
        
        // Fix spacing after punctuation
        text = text.replace(/([.,!?;])([A-Za-z0-9])/g, '$1 $2');
        
        // Clean up multiple spaces
        text = text.replace(/ +/g, ' ');
        
        return text;
    }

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

                // Remove typing indicator and create bot message element
                typingMsg.remove();
                const botMsg = document.createElement('p');
                botMsg.className = 'bot-message';
                botMsg.textContent = '';
                chatContent.appendChild(botMsg);
                chatContent.scrollTop = chatContent.scrollHeight;

                // Use non-streaming endpoint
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
                        // Remove typing indicator if still present
                        typingMsg.remove();
                        
                        // Display the response
                        if (data.response) {
                            // Set innerHTML to support HTML links, but sanitize first
                            botMsg.innerHTML = data.response;
                            
                            // Make product links clickable and styled
                            botMsg.querySelectorAll('a.product-link').forEach(link => {
                                link.style.color = 'var(--primary, #00d4ff)';
                                link.style.textDecoration = 'underline';
                                link.style.cursor = 'pointer';
                                link.addEventListener('click', (e) => {
                                    e.preventDefault();
                                    window.location.href = link.getAttribute('href');
                                });
                            });
                        } else if (data.error) {
                            botMsg.textContent = data.error;
                        } else {
                            botMsg.textContent = 'Error: Invalid response from server.';
                        }
                        
                        // Apply spacing fixes only to text content (not HTML)
                        if (!botMsg.innerHTML.includes('<a')) {
                            botMsg.textContent = fixTextSpacing(botMsg.textContent);
                        }
                        chatContent.scrollTop = chatContent.scrollHeight;
                    })
                    .catch(error => {
                        console.error('Fetch error:', error);
                        typingMsg.remove();
                        botMsg.textContent = 'Error occurred! Please try again.';
                        chatContent.scrollTop = chatContent.scrollHeight;
                    });
            }
        });
    }

    // Enhanced Navbar Scroll Behavior
    window.addEventListener("scroll", () => {
        const navbar = document.getElementById("navbar");
        if (navbar) {
        if (window.scrollY > 50) {
                navbar.classList.add("scrolled");
            } else {
                navbar.classList.remove("scrolled");
            }
        }
    });
    
    // Mobile menu toggle handlers - moved after chatbot initialization

    // Voice Chat Functionality
    const voiceChatToggle = document.getElementById("voiceChatToggle");
    const voiceChatToggleMobile = document.getElementById("voiceChatToggleMobile");
    const voiceChatModal = document.getElementById("voiceChatModal");
    const closeVoiceChatModal = document.getElementById("closeVoiceChatModal");
    const voiceRecordBtn = document.getElementById("voiceRecordBtn");
    const voiceStopBtn = document.getElementById("voiceStopBtn");
    const voiceChatContent = document.getElementById("voiceChatContent");
    const voiceStatus = document.getElementById("voiceStatus");

    let recognition = null;
    let isRecording = false;
    let synth = window.speechSynthesis;
    let isVoiceModalOpen = false; // Track if voice modal is open
    let errorCount = 0; // Track consecutive errors
    let maxErrors = 3; // Max errors before stopping
    let lastErrorTime = 0; // Track when last error occurred
    
    // Helper function to check if modal is open
    function isVoiceModalOpenCheck() {
        return voiceChatModal && voiceChatModal.classList.contains('open');
    }
    
    // Voice Chat Toggle Handlers
    function openVoiceChat() {
        if (voiceChatModal) {
            voiceChatModal.classList.add("open");
            isVoiceModalOpen = true;
        }
    }
    
    if (voiceChatToggle) {
        voiceChatToggle.addEventListener("click", (e) => {
            e.preventDefault();
            openVoiceChat();
        });
    }
    
    if (voiceChatToggleMobile) {
        voiceChatToggleMobile.addEventListener("click", (e) => {
            e.preventDefault();
            closeMobileMenu();
            setTimeout(() => {
                openVoiceChat();
            }, 300);
        });
    }

    // Check if browser supports Web Speech API
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        recognition = new SpeechRecognition();
        recognition.continuous = true;  // Enable continuous listening
        recognition.interimResults = true;  // Enable real-time feedback
        recognition.lang = 'en-US';

        recognition.onstart = () => {
            // Only proceed if modal is still open
            if (!isVoiceModalOpenCheck()) {
                stopAllVoiceActivities();
                return;
            }
            
            isRecording = true;
            voiceRecordBtn.style.display = 'none';
            voiceStopBtn.style.display = 'flex';
            voiceRecordBtn.classList.add('recording');
            
            // Cancel any ongoing speech when user starts speaking (interruption)
            synth.cancel();
            
            // Update visual indicators
            const voiceIndicator = document.getElementById('voiceIndicator');
            const voiceWaveform = document.getElementById('voiceWaveform');
            const voiceStatusText = document.getElementById('voiceStatus');
            
            if (voiceIndicator) {
                voiceIndicator.classList.add('listening');
                voiceIndicator.classList.remove('processing', 'speaking');
            }
            if (voiceWaveform) {
                voiceWaveform.style.display = 'flex';
                voiceWaveform.classList.add('active');
            }
            if (voiceStatusText) {
                voiceStatusText.textContent = 'Listening...';
                voiceStatusText.classList.add('listening');
                voiceStatusText.classList.remove('processing', 'speaking');
            }
        };

        recognition.onresult = (event) => {
            // Check if modal is still open
            if (!isVoiceModalOpenCheck()) {
                stopAllVoiceActivities();
                return;
            }
            
            // Get the final transcript (not interim results)
            let finalTranscript = '';
            let interimTranscript = '';
            let hasInterimResults = false;
            
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const transcript = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    finalTranscript += transcript + ' ';
                } else {
                    interimTranscript += transcript;
                    hasInterimResults = true;
                }
            }
            
            // Cancel speech immediately when user starts speaking (interim results = interruption)
            if (hasInterimResults && interimTranscript.trim()) {
                synth.cancel();
            }
            
            // Only process final results (not interim)
            if (finalTranscript.trim()) {
                // Cancel any ongoing speech when user speaks (final result)
                synth.cancel();
                
                // Update visual indicators
                const voiceIndicator = document.getElementById('voiceIndicator');
                const voiceWaveform = document.getElementById('voiceWaveform');
                const voiceStatusText = document.getElementById('voiceStatus');
                
                if (voiceIndicator) {
                    voiceIndicator.classList.remove('listening', 'speaking');
                    voiceIndicator.classList.add('processing');
                }
                if (voiceWaveform) {
                    voiceWaveform.style.display = 'none';
                }
                if (voiceStatusText) {
                    voiceStatusText.textContent = 'Processing your request...';
                    voiceStatusText.classList.remove('listening', 'speaking');
                    voiceStatusText.classList.add('processing');
                }

                // Send to chat endpoint (don't display text in voice interface)
                sendVoiceMessage(finalTranscript.trim());
            }
        };

        recognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            const voiceStatusText = document.getElementById('voiceStatus');
            const voiceIndicator = document.getElementById('voiceIndicator');
            
            const now = Date.now();
            // Reset error count if enough time has passed (30 seconds)
            if (now - lastErrorTime > 30000) {
                errorCount = 0;
            }
            errorCount++;
            lastErrorTime = now;
            
            let errorMessage = 'Error occurred';
            let shouldRestart = false;
            
            if (event.error === 'no-speech') {
                errorMessage = 'No speech detected. Please try again.';
                // Only auto-restart if we haven't hit max errors
                if (errorCount < maxErrors) {
                    shouldRestart = true;
                }
            } else if (event.error === 'audio-capture') {
                errorMessage = 'Microphone not found. Please check your microphone.';
            } else if (event.error === 'not-allowed') {
                errorMessage = 'Microphone permission denied. Please allow microphone access.';
            } else if (event.error === 'network') {
                errorMessage = 'Network error. Please check your connection.';
            } else if (event.error === 'aborted') {
                // Recognition was stopped manually, don't show error
                return;
            } else {
                errorMessage = `Error: ${event.error}. Please try again.`;
            }
            
            // Only show error if it's not a no-speech error or if we've hit max errors
            if (event.error !== 'no-speech' || errorCount >= maxErrors) {
                if (voiceStatusText) {
                    voiceStatusText.textContent = errorMessage;
                    voiceStatusText.classList.remove('listening', 'processing', 'speaking');
                }
                if (voiceIndicator) {
                    voiceIndicator.classList.remove('listening', 'processing', 'speaking');
                }
            }
            
            // Stop if critical error or too many errors
            if (event.error !== 'no-speech' || errorCount >= maxErrors) {
                stopRecording();
            } else if (shouldRestart && !isRecording && isVoiceModalOpenCheck()) {
                // Auto-restart after no-speech error with delay
                setTimeout(() => {
                    if (!isRecording && isVoiceModalOpenCheck() && errorCount < maxErrors) {
                        try {
                            isRecording = true;
                            recognition.start();
                        } catch (e) {
                            console.log('Auto-restart after no-speech:', e.message);
                            stopRecording();
                        }
                    }
                }, 1000);
            }
        };

        recognition.onend = () => {
            // Only auto-restart if modal is still open, recording flag is true, and we haven't hit max errors
            if (isRecording && isVoiceModalOpenCheck() && errorCount < maxErrors) {
                try {
                    // Small delay before restarting to avoid immediate restart issues
                    setTimeout(() => {
                        // Double-check modal is still open and error count is still low
                        if (isRecording && isVoiceModalOpenCheck() && errorCount < maxErrors) {
                            recognition.start();
                        } else {
                            stopRecording();
                        }
                    }, 200);
                } catch (error) {
                    // Recognition might already be starting, stop recording
                    console.log('Recognition restart error:', error.message);
                    stopRecording();
                }
            } else {
                stopRecording();
            }
        };

        if (voiceRecordBtn) {
            voiceRecordBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation(); // Prevent event bubbling to modal
                
                console.log('Voice record button clicked, isRecording:', isRecording);
                
                // Immediately set recording state to prevent double-clicks
                if (isRecording) {
                    console.log('Already recording, ignoring click');
                    return;
                }
                
                if (recognition) {
                    try {
                        // Request microphone permission first for better error handling
                        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
                            navigator.mediaDevices.getUserMedia({ audio: true })
                                .then(() => {
                                    // Permission granted, start recognition
                                    if (recognition && !isRecording) {
                                        console.log('Starting recognition...');
                                        isRecording = true;
                                        recognition.start();
                                    }
                                })
                                .catch((error) => {
                                    console.error('Microphone permission error:', error);
                                    const voiceStatusText = document.getElementById('voiceStatus');
                                    if (voiceStatusText) {
                                        voiceStatusText.textContent = 'Microphone permission required. Please allow access and try again.';
                                        voiceStatusText.classList.remove('listening', 'processing', 'speaking');
                                    }
                                    isRecording = false;
                                });
                        } else {
                            // Fallback for browsers without getUserMedia
                            if (recognition && !isRecording) {
                                console.log('Starting recognition (fallback)...');
                                isRecording = true;
                                recognition.start();
                            }
                        }
                    } catch (error) {
                        console.error('Error starting recognition:', error);
                        const voiceStatusText = document.getElementById('voiceStatus');
                        if (voiceStatusText) {
                            voiceStatusText.textContent = 'Error: Could not start voice recognition. Please check your microphone permissions.';
                            voiceStatusText.classList.remove('listening', 'processing', 'speaking');
                        }
                        isRecording = false;
                    }
                } else {
                    console.log('Recognition not available');
                }
            });
        }

        if (voiceStopBtn) {
            voiceStopBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation(); // Prevent event bubbling
                if (isRecording && recognition) {
                    stopRecording();
                }
            });
        }
    } else {
        if (voiceRecordBtn) {
            voiceRecordBtn.disabled = true;
            voiceRecordBtn.textContent = 'Voice not supported';
            voiceStatus.textContent = 'Your browser does not support voice recognition. Please use Chrome or Edge.';
        }
    }

    function stopRecording() {
        isRecording = false;
        try {
            recognition.stop();  // Stop recognition explicitly
        } catch (error) {
            // Ignore if already stopped
        }
        
        voiceRecordBtn.style.display = 'flex';
        voiceStopBtn.style.display = 'none';
        voiceRecordBtn.classList.remove('recording');
        
        // Reset visual indicators
        const voiceIndicator = document.getElementById('voiceIndicator');
        const voiceWaveform = document.getElementById('voiceWaveform');
        const voiceStatusText = document.getElementById('voiceStatus');
        
        if (voiceIndicator) {
            voiceIndicator.classList.remove('listening', 'processing', 'speaking');
        }
        if (voiceWaveform) {
            voiceWaveform.style.display = 'none';
        }
        // Only clear status if it's not an error message
        if (voiceStatusText) {
            const statusText = voiceStatusText.textContent.toLowerCase();
            if (!statusText.includes('error') && !statusText.includes('speaking') && !statusText.includes('microphone')) {
                voiceStatusText.textContent = '';
            }
            voiceStatusText.classList.remove('listening', 'processing', 'speaking');
        }
    }

    function sendVoiceMessage(message) {
        // Check if modal is still open before processing
        if (!isVoiceModalOpenCheck()) {
            stopAllVoiceActivities();
            return;
        }
        
        // Reset error count on successful message
        errorCount = 0;
        
        // Update visual to processing state
        const voiceIndicator = document.getElementById('voiceIndicator');
        const voiceStatusText = document.getElementById('voiceStatus');
        
        if (voiceIndicator) {
            voiceIndicator.classList.add('processing');
            voiceIndicator.classList.remove('listening', 'speaking');
        }
        if (voiceStatusText) {
            voiceStatusText.textContent = 'Processing...';
            voiceStatusText.classList.add('processing');
            voiceStatusText.classList.remove('listening', 'speaking');
        }

        // Use non-streaming endpoint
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
                // Check if modal is still open before processing
                if (!isVoiceModalOpenCheck()) {
                    stopAllVoiceActivities();
                    return;
                }
                
                let fullResponse = '';
                let isError = false;
                
                if (data.response) {
                    fullResponse = data.response;
                } else if (data.error) {
                    fullResponse = data.error;
                    isError = true;
                } else {
                    fullResponse = 'Error: Invalid response from server.';
                    isError = true;
                }
                
                // Don't speak error messages, only display them
                if (isError) {
                    const voiceStatusText = document.getElementById('voiceStatus');
                    const voiceIndicator = document.getElementById('voiceIndicator');
                    
                    if (voiceStatusText) {
                        voiceStatusText.textContent = fullResponse;
                        voiceStatusText.classList.remove('listening', 'processing', 'speaking');
                    }
                    if (voiceIndicator) {
                        voiceIndicator.classList.remove('listening', 'processing', 'speaking');
                    }
                    
                    // Don't restart after errors, let user click button again
                    stopRecording();
                    return;
                }
                
                // Speak the response only if it's not an error and modal is still open
                if (fullResponse.trim() && isVoiceModalOpenCheck() && !isError) {
                    // Update visual to speaking state
                    const voiceIndicator = document.getElementById('voiceIndicator');
                    const voiceStatusText = document.getElementById('voiceStatus');
                    
                    if (voiceIndicator) {
                        voiceIndicator.classList.remove('listening', 'processing');
                        voiceIndicator.classList.add('speaking');
                    }
                    if (voiceStatusText) {
                        voiceStatusText.textContent = 'Speaking...';
                        voiceStatusText.classList.remove('listening', 'processing');
                        voiceStatusText.classList.add('speaking');
                    }
                    
                    speakText(fullResponse);
                } else {
                    stopRecording();
                }
            })
            .catch(error => {
                console.error('Fetch error:', error);
                errorCount++;
                // Only show error if modal is still open, but don't speak it
                if (isVoiceModalOpenCheck()) {
                    const voiceStatusText = document.getElementById('voiceStatus');
                    const voiceIndicator = document.getElementById('voiceIndicator');
                    if (voiceStatusText) {
                        voiceStatusText.textContent = 'Error occurred. Please try again.';
                        voiceStatusText.classList.remove('listening', 'processing', 'speaking');
                    }
                    if (voiceIndicator) {
                        voiceIndicator.classList.remove('listening', 'processing', 'speaking');
                    }
                }
                // Don't restart after errors, let user click button again
                stopRecording();
            });
    }

    function speakText(text) {
        // Check if modal is still open before speaking
        if (!isVoiceModalOpenCheck()) {
            return; // Don't speak if modal is closed
        }
        
        // Cancel any ongoing speech
        synth.cancel();
        
        // Clean up text for natural speech
        let cleanText = text
            // Replace multiple dots/periods with a single period
            .replace(/\.{2,}/g, '.')
            // Replace multiple spaces with single space
            .replace(/\s+/g, ' ')
            // Remove excessive punctuation but keep sentence endings
            .replace(/[!]{2,}/g, '!')
            .replace(/[?]{2,}/g, '?')
            // Add space after periods if missing
            .replace(/\.([A-Z])/g, '. $1')
            // Add space after colons if missing
            .replace(/:([A-Z])/g, ': $1')
            // Add space after numbers if missing
            .replace(/(\d)([A-Z])/g, '$1 $2')
            // Clean up spacing around punctuation
            .trim();
        
        // Create speech utterance
        const utterance = new SpeechSynthesisUtterance(cleanText);
        utterance.rate = 0.95; // Slightly slower for clarity
        utterance.pitch = 1.0;
        utterance.volume = 1.0;
        utterance.lang = 'en-US';
        
        utterance.onstart = () => {
            // Visual already set to speaking state
        };
        
        utterance.onend = () => {
            // Check if modal is still open before auto-restarting
            if (!isVoiceModalOpenCheck()) {
                return; // Don't restart if modal is closed
            }
            
            // Only restart if we haven't hit max errors
            if (errorCount >= maxErrors) {
                stopRecording();
                return;
            }
            
            // Auto-restart listening after bot finishes speaking
            const voiceIndicator = document.getElementById('voiceIndicator');
            const voiceStatusText = document.getElementById('voiceStatus');
            
            if (voiceIndicator) {
                voiceIndicator.classList.remove('speaking', 'processing');
            }
            if (voiceStatusText) {
                voiceStatusText.textContent = '';
                voiceStatusText.classList.remove('speaking', 'processing');
            }
            
            // Restart recognition for continuous listening only if modal is open and error count is low
            if (!isRecording && isVoiceModalOpenCheck() && errorCount < maxErrors) {
                try {
                    // Small delay before restarting
                    setTimeout(() => {
                        if (!isRecording && isVoiceModalOpenCheck() && errorCount < maxErrors) {
                            isRecording = true;
                            recognition.start();
                        }
                    }, 500);
                } catch (error) {
                    console.log('Auto-restart recognition:', error.message);
                    // If restart fails, show button again
                    stopRecording();
                }
            }
        };
        
        utterance.onerror = (event) => {
            console.error('Speech synthesis error:', event.error);
            errorCount++;
            const voiceStatusText = document.getElementById('voiceStatus');
            const voiceIndicator = document.getElementById('voiceIndicator');
            if (voiceStatusText) {
                voiceStatusText.textContent = 'Error speaking. Please try again.';
                voiceStatusText.classList.remove('listening', 'processing', 'speaking');
            }
            if (voiceIndicator) {
                voiceIndicator.classList.remove('listening', 'processing', 'speaking');
            }
            // Don't restart after speech errors, let user click button again
            stopRecording();
        };
        
        synth.speak(utterance);
    }

    // Function to properly stop all voice activities
    function stopAllVoiceActivities() {
        // Set recording flag to false FIRST to prevent any auto-restarts
        isRecording = false;
        // Reset error count when stopping all activities
        errorCount = 0;
        
        // Stop recognition
        if (recognition) {
            try {
                recognition.stop();
            } catch (error) {
                console.log('Error stopping recognition:', error.message);
            }
        }
        
        // Cancel any ongoing speech
        synth.cancel();
        
        // Clear any pending speech utterances
        if (synth.speaking) {
            synth.cancel();
        }
        
        // Reset visual indicators
        const voiceIndicator = document.getElementById('voiceIndicator');
        const voiceWaveform = document.getElementById('voiceWaveform');
        const voiceStatusText = document.getElementById('voiceStatus');
        
        if (voiceIndicator) {
            voiceIndicator.classList.remove('listening', 'processing', 'speaking');
        }
        if (voiceWaveform) {
            voiceWaveform.style.display = 'none';
        }
        if (voiceStatusText) {
            voiceStatusText.textContent = '';
            voiceStatusText.classList.remove('listening', 'processing', 'speaking');
        }
        
        // Reset button states
        if (voiceRecordBtn) {
            voiceRecordBtn.style.display = 'flex';
            voiceRecordBtn.classList.remove('recording');
        }
        if (voiceStopBtn) {
            voiceStopBtn.style.display = 'none';
        }
    }

    if (closeVoiceChatModal) {
        closeVoiceChatModal.addEventListener('click', () => {
            // Stop all activities first
            stopAllVoiceActivities();
            // Mark modal as closed
            isVoiceModalOpen = false;
            // Close the modal
            voiceChatModal.classList.remove('open');
        });
    }

    if (voiceChatModal) {
        // Prevent clicks inside modal content from closing the modal
        // Allow all clicks inside the modal to work normally
        const voiceChatModalContent = voiceChatModal.querySelector('.modal-content');
        if (voiceChatModalContent) {
            voiceChatModalContent.addEventListener("click", (e) => {
                // Stop propagation to prevent any backdrop clicks from closing the modal
                // This ensures the modal only closes via the close button
                e.stopPropagation();
            });
        }
    }
    
    // Global ESC key handler for all modals and mobile menu
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            // Close chatbot modal
            if (chatbotModal && chatbotModal.classList.contains('open')) {
                chatbotModal.classList.remove("open");
            }
            // Close voice chat modal
            if (voiceChatModal && voiceChatModal.classList.contains('open')) {
                stopAllVoiceActivities();
                isVoiceModalOpen = false;
                voiceChatModal.classList.remove('open');
            }
            // Close mobile menu
            if (mobileMenu && mobileMenu.classList.contains('open')) {
                closeMobileMenu();
            }
        }
    });
});
