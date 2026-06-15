// --- GLOBAL VARIABLES ---
let videoStream = null;
let recognitionInterval = null;
let html5QrCode = null;
const charts = {}; // Use one object to manage all charts
let analyticsDataCache = null; // Cache data for CSV export
const mainView = document.getElementById('mainView');

// --- DYNAMIC PAGE LOADER ---
function showPage(pageId) {
    stopAllProcesses();
    const template = document.getElementById(`${pageId}-template`);
    if (template) {
        mainView.innerHTML = '';
        mainView.appendChild(template.content.cloneNode(true));
        mainView.style.display = (pageId === 'analyticsPage') ? 'block' : 'flex';
        // Run page-specific logic
        if (pageId === 'liveAttendancePage') startLiveCamera();
        else if (pageId === 'qrScannerPage') startQrScanner();
        else if (pageId === 'analyticsPage') renderAnalytics();
        else if (pageId === 'attendanceRecord') renderAttendance();
    }
}

function stopAllProcesses() {
    stopCamera();
    stopQrScanner();
}

// --- CAMERA & QR CONTROLS ---
async function startCamera(containerId) {
    if (videoStream) return;
    const container = document.getElementById(containerId);
    const video = document.getElementById('video');
    const overlayCanvas = document.getElementById('overlayCanvas');
    if (!container || !video || !overlayCanvas) { console.error("Camera elements not found!"); return; }
    container.appendChild(video); container.appendChild(overlayCanvas);
    video.style.display = 'block'; overlayCanvas.style.display = 'block';
    try {
        videoStream = await navigator.mediaDevices.getUserMedia({ video: true });
        video.srcObject = videoStream;
    } catch (err) { alert("Could not access webcam."); }
}

function stopCamera() {
    const video = document.getElementById('video');
    const overlayCanvas = document.getElementById('overlayCanvas');
    if (!video || !overlayCanvas) return;
    if (videoStream) {
        videoStream.getTracks().forEach(track => track.stop());
        videoStream = null;
    }
    if (recognitionInterval) {
        clearInterval(recognitionInterval);
        recognitionInterval = null;
    }
    video.style.display = 'none';
    overlayCanvas.style.display = 'none';
    overlayCanvas.getContext('2d').clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
    document.body.appendChild(video);
    document.body.appendChild(overlayCanvas);
}

function startQrScanner() {
    try {
        html5QrCode = new Html5Qrcode("qr-reader");
        const successCallback = async (decodedText) => {
            if (html5QrCode && html5QrCode.isScanning) html5QrCode.stop();
            const resultDiv = document.getElementById('qr-scan-result');
            resultDiv.textContent = `Scanned ${decodedText}. Verifying...`;
            const response = await fetch('/qr_scan', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ studentId: decodedText })
            });
            const result = await response.json();
            resultDiv.style.color = response.ok ? 'green' : 'red';
            resultDiv.textContent = result.message;
        };
        html5QrCode.start({ facingMode: "environment" }, { fps: 10, qrbox: 250 }, successCallback);
    } catch (e) { alert("QR Scanner failed to start."); }
}

function stopQrScanner() {
    if (html5QrCode && html5QrCode.isScanning) {
        html5QrCode.stop().catch(err => console.warn("QR scanner stop error:", err));
    }
    html5QrCode = null;
}

// --- AUTHENTICATION ---
async function register() {
    const username = document.getElementById('regName').value.trim();
    const password = document.getElementById('regPass').value;
    if (password !== document.getElementById('regCPass').value) return alert("Passwords do not match!");
    const response = await fetch('/register', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
    });
    const result = await response.json();
    alert(result.message);
    if (response.ok) showPage('loginPage');
}
async function login() {
    const username = document.getElementById('loginName').value.trim();
    const password = document.getElementById('loginPass').value;
    const response = await fetch('/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
    });
    const result = await response.json();
    if (response.ok) showPage('dashboard');
    else alert(result.message);
}
function logout() { showPage('loginPage'); }

// --- STUDENT ENROLLMENT & QR MODAL ---
function startEnrollmentCamera() { startCamera('webcam-container'); }
async function saveStudent() {
    const studentName = document.getElementById('stuName').value.trim();
    if (!studentName || studentName.includes(' ')) return alert("Student name cannot have spaces.");
    if (!videoStream) return alert("Please start the camera first.");
    const canvas = document.getElementById('canvas');
    canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
    const imageDataURL = canvas.toDataURL('image/jpeg');
    const response = await fetch('/enroll', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ studentId: studentName, imageDataURL: imageDataURL }),
    });
    const result = await response.json();
    if (response.ok) {
        document.getElementById('qrModalTitle').textContent = `Student ${studentName} Enrolled!`;
        document.getElementById('qrModalImage').src = result.qrCode;
        document.getElementById('qrModal').style.display = 'flex';
    } else { alert(result.message); }
}
function closeQrModal() {
    document.getElementById('qrModal').style.display = 'none';
    stopCamera();
    showPage('dashboard');
}

// --- LIVE ATTENDANCE ---
function startLiveCamera() {
    startCamera('live-webcam-container');
    recognitionInterval = setInterval(async () => {
        if (!videoStream) return;
        const canvas = document.getElementById('canvas');
        const overlayCanvas = document.getElementById('overlayCanvas');
        const overlayCtx = overlayCanvas.getContext('2d');
        const statusDiv = document.getElementById('recognition-status');
        canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
        const imageDataURL = canvas.toDataURL('image/jpeg');
        const response = await fetch('/recognize', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ imageDataURL })
        });
        const recognizedFaces = await response.json();
        overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
        const knownNames = new Set();
        recognizedFaces.forEach(face => {
            const [top, right, bottom, left] = face.location;
            const isKnown = face.name !== "Unknown";
            overlayCtx.strokeStyle = isKnown ? 'lime' : 'red';
            overlayCtx.lineWidth = 3;
            overlayCtx.strokeRect(left, top, right - left, bottom - top);
            if (isKnown) knownNames.add(face.name);
        });
        statusDiv.textContent = knownNames.size > 0 ? `Present: ${[...knownNames].join(', ')}` : "Scanning...";
        statusDiv.style.color = knownNames.size > 0 ? "green" : "#333";
    }, 2000);
}

// --- NEW PROFESSIONAL ANALYTICS FUNCTIONS ---
async function renderAnalytics(filters = {}) {
    // Build query string from filters
    const query = new URLSearchParams(filters).toString();
    const response = await fetch(`/analytics?${query}`);
    const data = await response.json();
    analyticsDataCache = data; // Cache the data for CSV export

    // Populate student filter dropdown (only on first load)
    const studentFilter = document.getElementById('studentFilter');
    if (studentFilter.options.length <= 1) {
        data.allStudents.forEach(name => {
            studentFilter.innerHTML += `<option value="${name}">${name}</option>`;
        });
    }

    // Update KPI Cards
    document.getElementById('totalStudents').textContent = data.summary.totalStudents || 0;
    document.getElementById('totalRecords').textContent = data.summary.totalRecords || 0;
    document.getElementById('busiestDay').textContent = data.summary.busiestDay || 'N/A';
    
    // Destroy old charts to prevent conflicts
    Object.values(charts).forEach(chart => chart.destroy());

    // Create Charts
    charts.dateChart = new Chart(document.getElementById('dateChart').getContext('2d'), {
        type: 'line',
        data: {
            labels: data.byDate.map(d => d.Date),
            datasets: [{ label: 'Students Present', data: data.byDate.map(d => d.count), borderColor: '#007BFF', tension: 0.1 }]
        }
    });
    charts.studentChart = new Chart(document.getElementById('studentChart').getContext('2d'), {
        type: 'bar',
        data: {
            labels: data.byStudent.map(s => s.Name),
            datasets: [{ label: 'Attendance %', data: data.byStudent.map(s => s.Percentage), backgroundColor: '#17a2b8' }]
        },
        options: { scales: { y: { beginAtZero: true, max: 100 } } }
    });
    charts.sourceChart = new Chart(document.getElementById('sourceChart').getContext('2d'), {
        type: 'pie',
        data: {
            labels: data.bySource.map(s => s.Source),
            datasets: [{ label: 'by Source', data: data.bySource.map(s => s.count), backgroundColor: ['#28a745', '#ffc107'] }]
        }
    });

    // Populate details table
    const detailsTable = document.querySelector('#detailsTable tbody');
    detailsTable.innerHTML = '';
    data.details.forEach(rec => {
        detailsTable.innerHTML += `<tr><td>${rec.ID}</td><td>${rec.Name}</td><td>${rec.Date}</td><td>${rec.Timestamp}</td><td>${rec.Source}</td></tr>`;
    });
}

function applyAnalyticsFilters() {
    const filters = {
        student: document.getElementById('studentFilter').value,
        start_date: document.getElementById('startDate').value,
        end_date: document.getElementById('endDate').value
    };
    // Remove empty filters
    Object.keys(filters).forEach(key => filters[key] === '' && delete filters[key]);
    renderAnalytics(filters);
}

function resetAnalyticsFilters() {
    document.getElementById('studentFilter').value = '';
    document.getElementById('startDate').value = '';
    document.getElementById('endDate').value = '';
    renderAnalytics();
}

function exportAnalyticsToCSV() {
    if (!analyticsDataCache || analyticsDataCache.details.length === 0) {
        alert("No data to export.");
        return;
    }
    const headers = "ID,Name,Date,Timestamp,Source\n";
    const rows = analyticsDataCache.details.map(rec => 
        `${rec.ID},${rec.Name},${rec.Date},${rec.Timestamp},${rec.Source}`
    ).join("\n");
    
    const csvContent = "data:text/csv;charset=utf-8," + headers + rows;
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", "attendance_report.csv");
    document.body.appendChild(link);
    link.click();
    link.remove();
}

// --- SIMPLE ATTENDANCE RECORD PAGE ---
async function renderAttendance() {
    const response = await fetch('/records');
    const records = await response.json();
    const tbody = document.getElementById('attendanceTable');
    tbody.innerHTML = "";
    records.forEach(rec => {
        tbody.innerHTML += `<tr><td>${rec.ID}</td><td>${rec.Name}</td><td>${rec.Date}</td><td><span class="status-present">${rec.Status}</span></td><td>${rec.Timestamp}</td><td>${rec.Source || 'N/A'}</td></tr>`;
    });
}

// --- INITIAL LOAD ---
showPage('createAccount');