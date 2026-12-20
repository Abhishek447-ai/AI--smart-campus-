// Centralized API Request Helper with Toast Notification Support
const api = {
    getToken() { return localStorage.getItem('token'); },
    getUser() {
        const u = localStorage.getItem('user');
        return u ? JSON.parse(u) : null;
    },
    getHeaders(extra = {}) {
        const h = { 'Content-Type': 'application/json', ...extra };
        const t = this.getToken();
        if (t) h['Authorization'] = `Bearer ${t}`;
        return h;
    },
    async request(endpoint, options = {}) {
        const url = `${API_BASE_URL}${endpoint}`;
        try {
            const response = await fetch(url, { ...options, headers: this.getHeaders(options.headers) });
            const data = await response.json();
            if (!response.ok) {
                if (response.status === 401 && !endpoint.includes('/auth/login')) {
                    localStorage.clear();
                    window.location.href = getPagePath('login.html');
                }
                throw new Error(data.error || 'Something went wrong');
            }
            return data;
        } catch (error) {
            if (error.name === 'TypeError' && error.message.includes('fetch')) {
                throw new Error('Backend is not running. Please open the backend folder and run `python app.py`.');
            }
            throw error;
        }
    },
    get(endpoint)        { return this.request(endpoint, { method: 'GET' }); },
    post(endpoint, body) { return this.request(endpoint, { method: 'POST', body: JSON.stringify(body) }); },
    put(endpoint, body)  { return this.request(endpoint, { method: 'PUT',  body: JSON.stringify(body) }); },
    delete(endpoint)     { return this.request(endpoint, { method: 'DELETE' }); },
};

// Helper to compute path to pages/ relative to current location
function getPagePath(page) {
    const isInPages = window.location.pathname.includes('/pages/');
    return isInPages ? page : `pages/${page}`;
}

// Toast Notification System
function showToast(message, type = 'success') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'fixed top-5 right-5 z-[9999] flex flex-col space-y-2';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    const colors = {
        success: 'bg-emerald-600 text-white',
        error:   'bg-rose-600 text-white',
        info:    'bg-indigo-600 text-white',
        warning: 'bg-amber-500 text-white',
    };
    const icons = { success: 'fa-check-circle', error: 'fa-exclamation-circle', info: 'fa-info-circle', warning: 'fa-exclamation-triangle' };
    toast.className = `flex items-center space-x-3 ${colors[type] || colors.info} px-4 py-3 rounded-xl shadow-2xl text-sm font-semibold max-w-sm transition-all duration-300`;
    toast.innerHTML = `<i class="fas ${icons[type] || icons.info}"></i><span>${message}</span>`;
    container.appendChild(toast);
    setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 300); }, 3500);
}
