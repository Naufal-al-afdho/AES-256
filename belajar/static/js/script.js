document.addEventListener('DOMContentLoaded', function() {
    console.log("DOM fully loaded and parsed. Initializing script.");

    // --- Cache DOM Elements (initial load) ---
    // Welcome/Login related elements
    const welcomeSection = document.getElementById('welcomeSection');
    const loginSection = document.getElementById('loginSection');
    const showLoginButton = document.getElementById('showLoginButton');
    const backButton = document.getElementById('backButton');
    const welcomeContentBox = document.getElementById('welcomeContentBox');
    const loginForm = document.getElementById('loginForm');
    const loginMessage = document.getElementById('loginMessage');
    const dashboardContainer = document.getElementById('dashboardContainer');

    // Encryption/Decryption related elements (these are 'let' because they are reassigned in initializeContentListeners())
    let encryptForm, encryptMessageDiv, encryptDownloadLinkDiv, encryptDownloadAnchor, encryptPasswordInput, encryptSubmitButton, encryptFileInput, encryptFileLabel;
    let decryptForm, decryptMessageDiv, decryptDownloadLinkDiv, decryptDownloadAnchor, decryptPasswordInput, decryptSubmitButton, decryptFileInput, decryptFileLabel;

    // --- Helper Functions ---
    /**
     * Displays a message in a designated message box and scrolls to it.
     * @param {HTMLElement} element - The message box element.
     * @param {string} message - The message text.
     * @param {'success' | 'error' | 'info'} type - The type of message (for styling).
     */
    function showMessage(element, message, type) {
        if (element) {
            element.classList.remove('visible', 'success', 'error', 'info');
            element.style.display = 'none';

            element.textContent = message;
            element.classList.add('message-box', type);
            element.style.display = 'block';

            void element.offsetWidth; // Force reflow

            element.classList.add('visible');

            setTimeout(() => {
                element.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }, 200);

            console.log(`Message displayed in ${element.id || 'unknown element'}: ${message} (${type})`);
        } else {
            console.warn(`Attempted to show message "${message}" but target element was null.`);
        }
    }

    /**
     * Hides all result/message divs for encryption and decryption, and removes 'visible' class.
     */
    function hideResults() {
        console.log("Hiding all results...");
        if (encryptMessageDiv) {
            encryptMessageDiv.classList.remove('visible');
            encryptMessageDiv.style.display = 'none';
            encryptMessageDiv.textContent = '';
        }
        if (encryptDownloadLinkDiv) {
            encryptDownloadLinkDiv.classList.remove('visible');
            encryptDownloadLinkDiv.style.display = 'none';
            if (encryptDownloadAnchor) encryptDownloadAnchor.href = '#';
        }
        if (decryptMessageDiv) {
            decryptMessageDiv.classList.remove('visible');
            decryptMessageDiv.style.display = 'none';
            decryptMessageDiv.textContent = '';
        }
        if (decryptDownloadLinkDiv) {
            decryptDownloadLinkDiv.classList.remove('visible');
            decryptDownloadLinkDiv.style.display = 'none';
            if (decryptDownloadAnchor) decryptDownloadAnchor.href = '#';
        }
    }

    // --- Function to delete a history entry ---
    async function deleteHistoryEntry(index) {
        if (!confirm('Apakah Anda yakin ingin menghapus riwayat ini?')) {
            return;
        }

        try {
            const response = await fetch('/api/history/delete', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ index_to_delete: index })
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({ message: 'Server error' }));
                throw new Error(`HTTP error! status: ${response.status}, message: ${errorData.message || 'unknown'}`);
            }
            const data = await response.json();

            if (data.success) {
                alert('Riwayat berhasil dihapus!');
                loadHistory(); // Refresh history after successful deletion
            } else {
                alert('Gagal menghapus riwayat: ' + (data.message || 'Pesan tidak diketahui.'));
            }
        } catch (error) {
            console.error('Error deleting history entry:', error);
            alert('Terjadi kesalahan saat menghapus riwayat: ' + error.message);
        }
    }

    // --- Function to load and display history ---
    async function loadHistory() {
        const historyTableBody = document.getElementById('history-table-body');
        if (!historyTableBody) {
            console.warn("History table body not found. Skipping history load.");
            return;
        }

        historyTableBody.innerHTML = '<tr><td colspan="6" style="text-align: center;">Memuat riwayat...</td></tr>';

        try {
            const response = await fetch('/api/history');
            if (!response.ok) {
                throw new Error(`Network response was not ok: ${response.status} ${response.statusText}`);
            }
            const data = await response.json();

            if (data.success && Array.isArray(data.history)) {
                historyTableBody.innerHTML = ''; // Clear existing table content

                if (data.history.length === 0) {
                    historyTableBody.innerHTML = '<tr><td colspan="6" style="text-align: center;">Belum ada riwayat aktivitas.</td></tr>';
                    return;
                }

                data.history.forEach((entry, index) => {
                    const row = document.createElement('tr');

                    // Kolom Tanggal
                    const dateTd = document.createElement('td');
                    dateTd.textContent = entry.tanggal || 'N/A';
                    row.appendChild(dateTd);

                    // Kolom Tipe
                    const typeTd = document.createElement('td');
                    typeTd.textContent = entry.tipe || 'N/A';
                    row.appendChild(typeTd);

                    // Kolom Nama File
                    const fileNameTd = document.createElement('td');
                    fileNameTd.textContent = entry.nama_file || 'N/A';
                    row.appendChild(fileNameTd);

                    // *** KOLOM PASSWORD: TAMPILKAN LANGSUNG ***
                    const passwordTd = document.createElement('td');
                    // Pastikan API Anda mengirim 'password_used'. Jika tidak, sesuaikan menjadi 'entry.password' atau nama properti yang benar.
                    passwordTd.textContent = entry.password_used ? String(entry.password_used) : 'N/A';
                    row.appendChild(passwordTd);
                    // *** AKHIR KOLOM PASSWORD ***

                    // Kolom Status
                    const statusTd = document.createElement('td');
                    statusTd.classList.add(entry.status && entry.status.startsWith('Gagal') ? 'status-failed' : 'status-success');
                    statusTd.textContent = entry.status || 'N/A';
                    row.appendChild(statusTd);

                    // Kolom Aksi (Tombol Hapus)
                    const actionTd = document.createElement('td');
                    const deleteBtn = document.createElement('button');
                    deleteBtn.textContent = 'Hapus';
                    deleteBtn.classList.add('btn', 'btn-danger', 'btn-sm');
                    deleteBtn.onclick = function() {
                        deleteHistoryEntry(index);
                    };
                    actionTd.appendChild(deleteBtn);
                    row.appendChild(actionTd);

                    historyTableBody.appendChild(row);
                });
            } else {
                const errorMessage = data.message || 'Pesan tidak diketahui dari server.';
                historyTableBody.innerHTML = `<tr><td colspan="6" style="text-align: center;">Gagal memuat riwayat: ${errorMessage}</td></tr>`;
                console.error("API history response indicates failure:", data);
            }
        } catch (error) {
            console.error('Error fetching history:', error);
            historyTableBody.innerHTML = `<tr><td colspan="6" style="text-align: center;">Terjadi kesalahan saat memuat riwayat. Silakan coba lagi nanti. (${error.message})</td></tr>`;
        }
    }

    // --- Event Listeners for Welcome/Login Transitions ---
    if (showLoginButton && welcomeContentBox && welcomeSection && loginSection) {
        showLoginButton.addEventListener('click', function() {
            welcomeContentBox.classList.add('slide-down-content');
            setTimeout(() => {
                welcomeSection.style.display = 'none';
                loginSection.classList.add('show-down');
            }, 800);
        });
    }

    if (backButton && loginSection && welcomeSection && welcomeContentBox) {
        backButton.addEventListener('click', function() {
            loginSection.classList.remove('show-down');
            if (loginMessage) loginMessage.textContent = '';
            if (loginForm) loginForm.reset();
            setTimeout(() => {
                welcomeSection.style.display = 'flex';
                welcomeContentBox.classList.remove('slide-down-content');
            }, 800);
        });
    }

    // --- Login Handling with AJAX ---
    if (loginForm) {
        loginForm.addEventListener('submit', async function(event) {
            event.preventDefault();
            if (loginMessage) showMessage(loginMessage, 'Memverifikasi...', 'info');

            const formData = new FormData(loginForm);

            try {
                const response = await fetch('/login', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const errorData = await response.json().catch(() => ({ message: 'Server responded with an error.' }));
                    throw new Error(`HTTP error! status: ${response.status}, message: ${errorData.message}`);
                }

                const data = await response.json();

                if (data.success) {
                    const container = document.querySelector('.container');
                    if (container) {
                        container.style.opacity = '0';
                        container.style.pointerEvents = 'none';
                    }
                    window.location.href = data.redirect_url;
                } else {
                    showMessage(loginMessage, data.message || 'Username atau password salah.', 'error');
                }
            } catch (error) {
                console.error('Error during login:', error);
                showMessage(loginMessage, `Terjadi kesalahan saat login: ${error.message}`, 'error');
            }
        });
    }

    // --- Event listener for dashboard navigation buttons ---
    const navButtons = document.querySelectorAll('.nav-button');
    const mainContent = document.getElementById('mainContent');

    if (navButtons.length > 0 && mainContent) {
        navButtons.forEach(button => {
            button.addEventListener('click', async function(event) {
                event.preventDefault();
                const targetContent = this.dataset.target;
                console.log(`Navigation button clicked: ${targetContent}`);

                navButtons.forEach(btn => btn.classList.remove('active'));
                this.classList.add('active');

                mainContent.classList.add('fade-out');

                setTimeout(async () => {
                    try {
                        const response = await fetch(`/${targetContent}`);
                        if (!response.ok) {
                            throw new Error(`Failed to load content: ${response.status} ${response.statusText}`);
                        }
                        const html = await response.text();
                        mainContent.innerHTML = html;
                        
                        mainContent.classList.remove('fade-out');
                        mainContent.classList.add('fade-in');

                        initializeContentListeners();

                        if (targetContent === 'history_content') {
                            loadHistory();
                        } else {
                            hideResults();
                        }

                    } catch (error) {
                        console.error('Error loading content:', error);
                        mainContent.innerHTML = `<p class="message-box error visible">Gagal memuat konten. Silakan coba lagi. (${error.message})</p>`;
                        mainContent.classList.remove('fade-out');
                        mainContent.classList.add('fade-in');
                    }
                }, 300);
            });
        });
    } else {
        console.warn("Navigation buttons or mainContent not found. Dashboard navigation might not work as expected.");
    }

    // --- Re-initializes content-specific listeners after new content is loaded via AJAX ---
    function initializeContentListeners() {
        console.log("Re-initializing content listeners for encrypt/decrypt forms and other dynamic elements...");

        encryptForm = document.getElementById('encryptForm');
        encryptMessageDiv = document.getElementById('encryptMessage');
        encryptDownloadLinkDiv = document.getElementById('encryptDownloadLink');
        encryptDownloadAnchor = encryptDownloadLinkDiv ? encryptDownloadLinkDiv.querySelector('a') : null;
        encryptPasswordInput = document.getElementById('encryptPassword');
        encryptSubmitButton = encryptForm ? encryptForm.querySelector('.submit-button') : null;
        encryptFileInput = document.getElementById('encryptFile');
        encryptFileLabel = encryptFileInput ? encryptFileInput.nextElementSibling : null;

        hideResults(); // Clear messages and download links when re-initializing forms

        if (encryptForm) {
            encryptForm.removeEventListener('submit', handleEncryptFormSubmit);
            encryptForm.addEventListener('submit', handleEncryptFormSubmit);
            encryptForm.reset();

            if (encryptFileInput && encryptFileLabel) {
                encryptFileInput.removeEventListener('change', handleEncryptFileChange);
                encryptFileInput.addEventListener('change', handleEncryptFileChange);
                encryptFileLabel.classList.remove('has-file');
                encryptFileLabel.textContent = '';
                encryptFileLabel.removeAttribute('data-after');
            }
        }

        decryptForm = document.getElementById('decryptForm');
        decryptMessageDiv = document.getElementById('decryptMessage');
        decryptDownloadLinkDiv = document.getElementById('decryptDownloadLink');
        decryptDownloadAnchor = decryptDownloadLinkDiv ? decryptDownloadLinkDiv.querySelector('a') : null;
        decryptPasswordInput = document.getElementById('decryptPassword');
        decryptSubmitButton = decryptForm ? decryptForm.querySelector('.submit-button') : null;
        decryptFileInput = document.getElementById('decryptFile');
        decryptFileLabel = decryptFileInput ? decryptFileInput.nextElementSibling : null;

        if (decryptForm) {
            decryptForm.removeEventListener('submit', handleDecryptFormSubmit);
            decryptForm.addEventListener('submit', handleDecryptFormSubmit);
            decryptForm.reset();

            if (decryptFileInput && decryptFileLabel) {
                decryptFileInput.removeEventListener('change', handleDecryptFileChange);
                decryptFileInput.addEventListener('change', handleDecryptFileChange);
                decryptFileLabel.classList.remove('has-file');
                decryptFileLabel.textContent = '';
                decryptFileLabel.removeAttribute('data-after');
            }
        }
    }

    // --- File Input Change Handlers ---
    function handleEncryptFileChange() {
        if (encryptFileInput && encryptFileLabel) {
            if (encryptFileInput.files.length > 0) {
                encryptFileLabel.classList.add('has-file');
                encryptFileLabel.setAttribute('data-after', encryptFileInput.files[0].name);
                encryptFileLabel.textContent = `File Terpilih: ${encryptFileInput.files[0].name}`;
            } else {
                encryptFileLabel.classList.remove('has-file');
                encryptFileLabel.textContent = '';
                encryptFileLabel.removeAttribute('data-after');
            }
        }
    }

    function handleDecryptFileChange() {
        if (decryptFileInput && decryptFileLabel) {
            if (decryptFileInput.files.length > 0) {
                decryptFileLabel.classList.add('has-file');
                decryptFileLabel.setAttribute('data-after', decryptFileInput.files[0].name);
                decryptFileLabel.textContent = `File Terpilih: ${decryptFileInput.files[0].name}`;
            } else {
                decryptFileLabel.classList.remove('has-file');
                decryptFileLabel.textContent = '';
                decryptFileLabel.removeAttribute('data-after');
            }
        }
    }

    // --- Handlers for Encrypt/Decrypt Forms (separated for clarity and reusability) ---
    async function handleEncryptFormSubmit(event) {
        event.preventDefault();
        console.log("Encrypt form submitted.");

        hideResults();

        if (encryptSubmitButton) {
            encryptSubmitButton.disabled = true;
            encryptSubmitButton.textContent = 'Memproses...';
            encryptSubmitButton.classList.add('button-loading');
        }

        const formData = new FormData(this);
        formData.set('password', (encryptPasswordInput ? encryptPasswordInput.value.trim() : ''));

        try {
            const response = await fetch('/api/encrypt', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok && data.success) {
                showMessage(encryptMessageDiv, data.message, 'success');
                if (encryptDownloadAnchor && data.download_url) {
                    encryptDownloadAnchor.href = data.download_url;
                    encryptDownloadLinkDiv.style.display = 'block';
                    encryptDownloadLinkDiv.classList.add('visible');
                }
                loadHistory();
            } else {
                const errorMessage = data.message || 'Gagal mengenkripsi file. Pesan tidak diketahui.';
                showMessage(encryptMessageDiv, errorMessage, 'error');
            }
        } catch (error) {
            console.error('Error during encryption:', error);
            showMessage(encryptMessageDiv, `Terjadi kesalahan saat enkripsi: ${error.message}`, 'error');
        } finally {
            if (encryptSubmitButton) {
                encryptSubmitButton.disabled = false;
                encryptSubmitButton.textContent = 'Enkripsi';
                encryptSubmitButton.classList.remove('button-loading');
            }
            if (encryptFileInput) {
                encryptFileInput.value = '';
                handleEncryptFileChange();
            }
            if (encryptPasswordInput) {
                encryptPasswordInput.value = '';
            }
        }
    }

    async function handleDecryptFormSubmit(event) {
        event.preventDefault();
        console.log("Decrypt form submitted.");

        hideResults();

        if (decryptSubmitButton) {
            decryptSubmitButton.disabled = true;
            decryptSubmitButton.textContent = 'Memproses...';
            decryptSubmitButton.classList.add('button-loading');
        }

        const formData = new FormData(this);
        formData.set('password', (decryptPasswordInput ? decryptPasswordInput.value.trim() : ''));

        try {
            const response = await fetch('/api/decrypt', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();

            if (response.ok && data.success) {
                showMessage(decryptMessageDiv, data.message, 'success');
                if (decryptDownloadAnchor && data.download_url) {
                    decryptDownloadAnchor.href = data.download_url;
                    decryptDownloadLinkDiv.style.display = 'block';
                    decryptDownloadLinkDiv.classList.add('visible');
                }
                loadHistory();
            } else {
                const errorMessage = data.message || 'Gagal mendekripsi file. Pesan tidak diketahui.';
                showMessage(decryptMessageDiv, errorMessage, 'error');
            }
        } catch (error) {
            console.error('Error during decryption:', error);
            showMessage(decryptMessageDiv, `Terjadi kesalahan saat dekripsi: ${error.message}`, 'error');
        } finally {
            if (decryptSubmitButton) {
                decryptSubmitButton.disabled = false;
                decryptSubmitButton.textContent = 'Dekripsi';
                decryptSubmitButton.classList.remove('button-loading');
            }
            if (decryptFileInput) {
                decryptFileInput.value = '';
                handleDecryptFileChange();
            }
            if (decryptPasswordInput) {
                decryptPasswordInput.value = '';
            }
        }
    }

    // --- Initial dashboard content load ---
    const initialActiveButton = document.querySelector('.nav-button.active');
    if (initialActiveButton) {
        initialActiveButton.click();
    } else {
        const dashboardHomeButton = document.querySelector('.nav-button[data-target="dashboard_home_content"]');
        if (dashboardHomeButton) {
            dashboardHomeButton.click();
        } else {
            console.warn("No initial active dashboard button found. Defaulting to home content failed or not applicable.");
        }
    }

    // --- Logout ---
    const logoutButton = document.getElementById('logoutButton');
    if (logoutButton) {
        logoutButton.addEventListener('click', async function(event) {
            event.preventDefault();
            try {
                const response = await fetch('/logout_action');
                const data = await response.json();
                if (data.success) {
                    window.location.href = data.redirect_url;
                } else {
                    alert('Gagal logout: ' + (data.message || 'Pesan tidak diketahui.'));
                }
            } catch (error) {
                console.error('Error during logout:', error);
                alert('Terjadi kesalahan saat logout. Silakan coba lagi.');
            }
        });
    }
});