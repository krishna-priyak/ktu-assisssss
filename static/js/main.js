document.addEventListener('DOMContentLoaded', () => {
    const chatForm = document.getElementById('chat-form');
    const userInput = document.getElementById('user-input');
    const chatMessages = document.getElementById('chat-messages');
    const sendBtn = document.getElementById('send-btn');
    const clearBtn = document.getElementById('clear-btn');
    const uploadBtn = document.getElementById('upload-btn');
    const pdfUpload = document.getElementById('pdf-upload');
    
    // New elements for Answer Key feature
    const generateKeyBtn = document.getElementById('generate-key-btn');
    const qpaperUpload = document.getElementById('qpaper-upload');
    const reviewModal = document.getElementById('review-modal');
    const closeModalBtn = document.getElementById('close-modal-btn');
    const downloadPdfBtn = document.getElementById('download-pdf-btn');
    const answerKeyTextarea = document.getElementById('answer-key-textarea');

    // Prevent submitting empty messages
    userInput.addEventListener('input', () => {
        sendBtn.disabled = userInput.value.trim() === '';
    });

    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const message = userInput.value.trim();
        if (!message) return;

        // Add user message to UI
        appendMessage('user', message);
        
        // Clear input
        userInput.value = '';
        sendBtn.disabled = true;

        // Show typing indicator
        const typingId = showTypingIndicator();

        try {
            // Send request to Flask backend
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message: message })
            });

            const data = await response.json();
            
            // Remove typing indicator
            removeElement(typingId);

            // Add assistant message
            appendMessage('assistant', data.response);

        } catch (error) {
            console.error('Error:', error);
            removeElement(typingId);
            appendMessage('assistant', 'Sorry, there was an error communicating with the server.');
        }
    });

    clearBtn.addEventListener('click', () => {
        chatMessages.innerHTML = `
            <div class="message assistant">
                <div class="avatar"><i class="fa-solid fa-robot"></i></div>
                <div class="content">Hello! I am the KTU Industrial Safety Assistant. Ask me a question about your notes!</div>
            </div>
        `;
    });

    // Trigger file input when upload button is clicked
    uploadBtn.addEventListener('click', () => {
        pdfUpload.click();
    });

    // Handle file selection and upload
    pdfUpload.addEventListener('change', async () => {
        if (!pdfUpload.files || pdfUpload.files.length === 0) return;

        const files = pdfUpload.files;
        const formData = new FormData();
        
        for (let i = 0; i < files.length; i++) {
            formData.append('files', files[i]);
        }

        // Show parsing message
        appendMessage('assistant', `Uploading and processing ${files.length} PDF(s)... Please wait.`);
        const typingId = showTypingIndicator();

        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            removeElement(typingId);
            
            if (response.ok) {
                appendMessage('assistant', `✅ ${data.response}`);
            } else {
                appendMessage('assistant', `❌ ${data.response}`);
            }

        } catch (error) {
            console.error('Error uploading:', error);
            removeElement(typingId);
            appendMessage('assistant', '❌ Sorry, there was an error uploading the files.');
        }

        // Reset the input
        pdfUpload.value = '';
    });

    // Answer Key Logic
    generateKeyBtn.addEventListener('click', () => {
        qpaperUpload.click();
    });

    qpaperUpload.addEventListener('change', async () => {
        if (!qpaperUpload.files || qpaperUpload.files.length === 0) return;

        const file = qpaperUpload.files[0];
        const formData = new FormData();
        formData.append('file', file);

        appendMessage('assistant', `Processing Question Paper: ${file.name}... This might take a minute as I search the notes for every question.`);
        const typingId = showTypingIndicator();

        try {
            const response = await fetch('/generate_key', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            removeElement(typingId);

            if (response.ok) {
                appendMessage('assistant', `✅ Finished generating the answer key! Review it in the pop-up window.`);
                // Show modal, populate text and preview
                answerKeyTextarea.value = data.response;
                if (typeof marked !== 'undefined') {
                    document.getElementById('answer-key-preview').innerHTML = marked.parse(data.response);
                } else {
                    document.getElementById('answer-key-preview').innerText = data.response;
                }
                
                // Reset active tab to Preview
                const modalBody = reviewModal.querySelector('.modal-body');
                modalBody.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
                modalBody.querySelector('[data-tab="preview"]').classList.add('active');
                document.getElementById('answer-key-preview').classList.remove('hidden');
                document.getElementById('answer-key-edit-pane').classList.add('hidden');
                
                reviewModal.classList.remove('hidden');
            } else {
                appendMessage('assistant', `❌ Error: ${data.response}`);
            }
        } catch (error) {
            console.error('Error generating key:', error);
            removeElement(typingId);
            appendMessage('assistant', '❌ Sorry, there was an error communicating with the server.');
        }

        qpaperUpload.value = '';
    });

    closeModalBtn.addEventListener('click', () => {
        reviewModal.classList.add('hidden');
    });

    downloadPdfBtn.addEventListener('click', async () => {
        const content = answerKeyTextarea.value;
        downloadPdfBtn.disabled = true;
        downloadPdfBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';

        try {
            const response = await fetch('/download_pdf', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ content: content, filename: 'Answer_Key.pdf' })
            });

            if (response.ok) {
                // Get the blob from the response
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.style.display = 'none';
                a.href = url;
                a.download = 'Answer_Key.pdf';
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                a.remove();
                reviewModal.classList.add('hidden');
            } else {
                const data = await response.json();
                alert('Error creating PDF: ' + data.response);
            }
        } catch (error) {
            console.error('Error downloading PDF:', error);
            alert('Failed to download PDF.');
        } finally {
            downloadPdfBtn.disabled = false;
            downloadPdfBtn.innerHTML = '<i class="fa-solid fa-download"></i> Download PDF';
        }
    });

    // Evaluate Answer Sheet Logic
    const evaluateBtn = document.getElementById('evaluate-btn');
    const answersheetUpload = document.getElementById('answersheet-upload');
    const strictnessSelect = document.getElementById('strictness-select');
    const evaluationModal = document.getElementById('evaluation-modal');
    const closeEvalModalBtn = document.getElementById('close-eval-modal-btn');
    const downloadEvalPdfBtn = document.getElementById('download-eval-pdf-btn');
    const evaluationTextarea = document.getElementById('evaluation-textarea');

    evaluateBtn.addEventListener('click', () => {
        const currentAnswerKey = answerKeyTextarea.value.trim();
        if (!currentAnswerKey) {
            alert("Please generate or provide an Answer Key first before evaluating.");
            return;
        }
        answersheetUpload.click();
    });

    answersheetUpload.addEventListener('change', async () => {
        if (!answersheetUpload.files || answersheetUpload.files.length === 0) return;

        const file = answersheetUpload.files[0];
        const strictness = strictnessSelect.value;
        const answerKey = answerKeyTextarea.value;
        
        const formData = new FormData();
        formData.append('file', file);
        formData.append('answer_key', answerKey);
        formData.append('strictness', strictness);

        appendMessage('assistant', `Evaluating Answer Sheet: ${file.name} with ${strictness} strictness... This will take a moment.`);
        const typingId = showTypingIndicator();

        try {
            const response = await fetch('/evaluate_sheet', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            removeElement(typingId);

            if (response.ok) {
                appendMessage('assistant', `✅ Finished evaluating the answer sheet! Review the report in the pop-up window.`);
                // Show modal, populate text and preview
                evaluationTextarea.value = data.response;
                if (typeof marked !== 'undefined') {
                    document.getElementById('evaluation-preview').innerHTML = marked.parse(data.response);
                } else {
                    document.getElementById('evaluation-preview').innerText = data.response;
                }
                
                // Reset active tab to Preview
                const modalBody = evaluationModal.querySelector('.modal-body');
                modalBody.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
                modalBody.querySelector('[data-tab="preview"]').classList.add('active');
                document.getElementById('evaluation-preview').classList.remove('hidden');
                document.getElementById('evaluation-edit-pane').classList.add('hidden');
                
                evaluationModal.classList.remove('hidden');
            } else {
                appendMessage('assistant', `❌ Error: ${data.response}`);
            }
        } catch (error) {
            console.error('Error evaluating sheet:', error);
            removeElement(typingId);
            appendMessage('assistant', '❌ Sorry, there was an error communicating with the server.');
        }

        answersheetUpload.value = '';
    });

    closeEvalModalBtn.addEventListener('click', () => {
        evaluationModal.classList.add('hidden');
    });

    downloadEvalPdfBtn.addEventListener('click', async () => {
        const content = evaluationTextarea.value;
        downloadEvalPdfBtn.disabled = true;
        downloadEvalPdfBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';

        try {
            const response = await fetch('/download_pdf', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ content: content, filename: 'Evaluation_Report.pdf' })
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.style.display = 'none';
                a.href = url;
                a.download = 'Evaluation_Report.pdf';
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                a.remove();
                evaluationModal.classList.add('hidden');
            } else {
                const data = await response.json();
                alert('Error creating PDF: ' + data.response);
            }
        } catch (error) {
            console.error('Error downloading PDF:', error);
            alert('Failed to download PDF.');
        } finally {
            downloadEvalPdfBtn.disabled = false;
            downloadEvalPdfBtn.innerHTML = '<i class="fa-solid fa-download"></i> Download PDF';
        }
    });

    // Configure marked to handle line breaks like Github Flavored Markdown
    if (typeof marked !== 'undefined') {
        marked.setOptions({
            breaks: true,
            gfm: true
        });
    }

    function appendMessage(role, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        const iconClass = role === 'user' ? 'fa-user' : 'fa-robot';
        
        let formattedContent;
        if (role === 'user') {
            const div = document.createElement('div');
            div.innerText = content;
            formattedContent = div.innerHTML.replace(/\n/g, '<br>');
        } else {
            if (typeof marked !== 'undefined') {
                formattedContent = marked.parse(content);
            } else {
                formattedContent = content.replace(/\n/g, '<br>');
            }
        }

        messageDiv.innerHTML = `
            <div class="avatar"><i class="fa-solid ${iconClass}"></i></div>
            <div class="content">${formattedContent}</div>
        `;
        
        chatMessages.appendChild(messageDiv);
        scrollToBottom();
    }

    function showTypingIndicator() {
        const id = 'typing-' + Date.now();
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message assistant';
        typingDiv.id = id;
        
        typingDiv.innerHTML = `
            <div class="avatar"><i class="fa-solid fa-robot"></i></div>
            <div class="content">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        
        chatMessages.appendChild(typingDiv);
        scrollToBottom();
        return id;
    }

    function removeElement(id) {
        const element = document.getElementById(id);
        if (element) {
            element.remove();
        }
    }

    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Clear Knowledge Base Logic
    const clearDbBtn = document.getElementById('clear-db-btn');
    if (clearDbBtn) {
        clearDbBtn.addEventListener('click', async () => {
            if (!confirm("Are you sure you want to clear the knowledge base? This will delete the loaded textbooks from the database.")) {
                return;
            }
            
            appendMessage('assistant', "Clearing knowledge base... Please wait.");
            const typingId = showTypingIndicator();
            
            try {
                const response = await fetch('/clear_db', {
                    method: 'POST'
                });
                
                const data = await response.json();
                removeElement(typingId);
                
                if (response.ok) {
                    appendMessage('assistant', `✅ ${data.response}`);
                } else {
                    appendMessage('assistant', `❌ Error: ${data.response}`);
                }
            } catch (error) {
                console.error('Error clearing database:', error);
                removeElement(typingId);
                appendMessage('assistant', '❌ Sorry, there was an error clearing the database.');
            }
        });
    }

    // Modal tab switching logic
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.getAttribute('data-tab');
            const modalName = btn.getAttribute('data-modal');
            
            const modalBody = btn.closest('.modal-body');
            modalBody.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            if (modalName === 'review') {
                const previewPane = document.getElementById('answer-key-preview');
                const editPane = document.getElementById('answer-key-edit-pane');
                const textarea = document.getElementById('answer-key-textarea');
                
                if (tabName === 'preview') {
                    if (typeof marked !== 'undefined') {
                        previewPane.innerHTML = marked.parse(textarea.value);
                    } else {
                        previewPane.innerText = textarea.value;
                    }
                    previewPane.classList.remove('hidden');
                    editPane.classList.add('hidden');
                } else {
                    editPane.classList.remove('hidden');
                    previewPane.classList.add('hidden');
                }
            } else if (modalName === 'evaluation') {
                const previewPane = document.getElementById('evaluation-preview');
                const editPane = document.getElementById('evaluation-edit-pane');
                const textarea = document.getElementById('evaluation-textarea');
                
                if (tabName === 'preview') {
                    if (typeof marked !== 'undefined') {
                        previewPane.innerHTML = marked.parse(textarea.value);
                    } else {
                        previewPane.innerText = textarea.value;
                    }
                    previewPane.classList.remove('hidden');
                    editPane.classList.add('hidden');
                } else {
                    editPane.classList.remove('hidden');
                    previewPane.classList.add('hidden');
                }
            }
        });
    });
});
