// Auth, session management, and global layout injection
document.addEventListener("DOMContentLoaded", () => {
    checkAuthentication();
    injectLayout();
    loadNotificationCount();
});

function checkAuthentication() {
    const token = api.getToken();
    const user = api.getUser();
    const path = window.location.pathname;
    const isPublicPage = path.endsWith("login.html") || path.endsWith("index.html") || path === "/";

    if (isPublicPage) {
        if (token && user) redirectToDashboard(user.role);
        return;
    }
    if (!token || !user) {
        localStorage.clear();
        window.location.href = getPagePath('login.html');
        return;
    }
    // Role protection
    const adminPages = ["admin-dashboard.html","students.html","faculty.html","departments.html","subjects.html","analytics.html"];
    const currentPage = path.split('/').pop();
    if (adminPages.includes(currentPage) && user.role !== 'admin') {
        redirectToDashboard(user.role);
    }
    if (currentPage === "faculty-dashboard.html" && user.role !== 'faculty') redirectToDashboard(user.role);
    if (currentPage === "student-dashboard.html" && user.role !== 'student')  redirectToDashboard(user.role);
}

function redirectToDashboard(role) {
    const map = { admin: 'admin-dashboard.html', faculty: 'faculty-dashboard.html', student: 'student-dashboard.html' };
    window.location.href = getPagePath(map[role] || 'login.html');
}

function logout() {
    localStorage.clear();
    window.location.href = getPagePath('login.html');
}

async function loadNotificationCount() {
    try {
        const user = api.getUser();
        if (!user) return;
        const res = await api.get('/notifications/unread-count');
        const badge = document.getElementById('notif-badge');
        if (badge && res.count > 0) {
            badge.textContent = res.count;
            badge.classList.remove('hidden');
        }
    } catch (_) { /* silent */ }
}

function injectLayout() {
    const user = api.getUser();
    if (!user) return;

    const sidebarEl  = document.getElementById('sidebar-container');
    const headerEl   = document.getElementById('header-container');
    const currentPage = window.location.pathname.split('/').pop();

    function navItem(href, icon, label) {
        const active = href.includes(currentPage) ? 'active' : '';
        return `<a href="${href}" class="nav-item ${active}"><i class="fas ${icon} w-5 text-center"></i><span>${label}</span></a>`;
    }

    // Build menu based on role
    let menu = '';
    const base = '';  // all pages are in pages/

    if (user.role === 'admin') {
        menu = `
            ${navItem('admin-dashboard.html',   'fa-chart-pie',          'Dashboard')}
            ${navItem('students.html',           'fa-user-graduate',      'Students')}
            ${navItem('faculty.html',            'fa-chalkboard-teacher', 'Faculty')}
            ${navItem('departments.html',        'fa-building',           'Departments')}
            ${navItem('subjects.html',           'fa-book',               'Subjects')}
            ${navItem('timetable.html',          'fa-calendar-alt',       'Timetable')}
            ${navItem('notices.html',            'fa-bullhorn',           'Notices')}
            ${navItem('analytics.html',          'fa-chart-line',         'Analytics')}
            ${navItem('iot.html',                'fa-microchip',          'IoT Monitor')}
            ${navItem('ai.html',                 'fa-robot',              'AI Tools')}
        `;
    } else if (user.role === 'faculty') {
        menu = `
            ${navItem('faculty-dashboard.html', 'fa-chart-pie',          'Dashboard')}
            ${navItem('attendance.html',         'fa-calendar-check',     'Attendance')}
            ${navItem('marks.html',              'fa-poll',               'Marks Entry')}
            ${navItem('assignments.html',        'fa-tasks',              'Assignments')}
            ${navItem('notices.html',            'fa-bullhorn',           'Notices')}
            ${navItem('iot.html',                'fa-microchip',          'IoT Monitor')}
            ${navItem('ai.html',                 'fa-robot',              'AI Tools')}
        `;
    } else {
        menu = `
            ${navItem('student-dashboard.html', 'fa-chart-pie',          'Dashboard')}
            ${navItem('attendance.html',         'fa-calendar-alt',       'Attendance')}
            ${navItem('marks.html',              'fa-graduation-cap',     'My Marks')}
            ${navItem('assignments.html',        'fa-tasks',              'Assignments')}
            ${navItem('notices.html',            'fa-bullhorn',           'Notices')}
            ${navItem('iot.html',                'fa-microchip',          'IoT Monitor')}
            ${navItem('ai.html',                 'fa-robot',              'AI Tools')}
        `;
    }

    if (sidebarEl) {
        sidebarEl.className = 'sidebar';
        sidebarEl.innerHTML = `
            <div class="p-5 border-b border-white/[0.07]">
                <div class="flex items-center gap-3">
                    <div class="bg-indigo-600 h-9 w-9 rounded-xl flex items-center justify-center shadow-lg">
                        <i class="fas fa-graduation-cap text-white text-sm"></i>
                    </div>
                    <div>
                        <div class="font-bold text-sm text-white leading-tight">Smart Campus</div>
                        <div class="text-[10px] text-indigo-400 font-semibold uppercase tracking-wider">Full AI System</div>
                    </div>
                </div>
            </div>
            <nav class="flex-1 p-3 space-y-0.5 overflow-y-auto">
                ${menu}
            </nav>
            <div class="p-3 border-t border-white/[0.07]">
                <button onclick="logout()" class="w-full flex items-center gap-2 px-3 py-2.5 rounded-lg text-rose-400 hover:bg-rose-400/10 transition text-sm font-semibold">
                    <i class="fas fa-sign-out-alt w-5 text-center"></i> Log Out
                </button>
            </div>
        `;
    }

    if (headerEl) {
        headerEl.className = 'bg-[#0f1117]/80 backdrop-blur-md border-b border-white/[0.07] px-8 py-4 flex items-center justify-between sticky top-0 z-50';
        headerEl.innerHTML = `
            <h2 class="font-bold text-lg text-white">${document.title.split(' - ')[0]}</h2>
            <div class="flex items-center gap-4">
                <!-- Notification Bell -->
                <div class="relative">
                    <button onclick="window.location.href='${getPagePath('notices.html')}'" class="relative p-2 rounded-xl bg-white/5 hover:bg-white/10 transition text-slate-400 hover:text-white">
                        <i class="fas fa-bell text-sm"></i>
                        <span id="notif-badge" class="hidden absolute -top-1 -right-1 bg-rose-500 text-white text-[9px] font-bold rounded-full h-4 w-4 flex items-center justify-center">0</span>
                    </button>
                </div>
                <div class="flex items-center gap-3">
                    <div class="text-right">
                        <div class="text-sm font-semibold text-white leading-tight">${user.name}</div>
                        <div class="text-[10px] font-bold uppercase tracking-wider text-indigo-400">${user.role}</div>
                    </div>
                    <div class="h-9 w-9 rounded-xl bg-indigo-600 flex items-center justify-center text-white font-bold text-sm uppercase shadow">
                        ${user.name.charAt(0)}
                    </div>
                </div>
            </div>
        `;
    }
}
