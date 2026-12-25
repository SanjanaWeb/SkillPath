(function () {
  // Password show/hide toggles
  document.querySelectorAll('[data-toggle-password]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var target = document.getElementById(btn.getAttribute('data-toggle-password'));
      var icon = btn.querySelector('.material-symbols-outlined');
      if (!target) return;
      var isHidden = target.type === 'password';
      target.type = isHidden ? 'text' : 'password';
      btn.setAttribute('aria-pressed', isHidden ? 'true' : 'false');
      btn.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
      if (icon) icon.textContent = isHidden ? 'visibility_off' : 'visibility';
    });
  });

  // Workspace sidebar drawer toggle on mobile
  var sidebarToggle = document.querySelector('[data-sidebar-toggle]');
  var sidebar = document.querySelector('.workspace-sidebar');
  var backdrop = document.getElementById('sidebar-backdrop');
  if (sidebarToggle && sidebar) {
    sidebarToggle.addEventListener('click', function () {
      var open = sidebar.classList.toggle('is-open');
      if (backdrop) backdrop.hidden = !open;
    });
  }
  if (backdrop && sidebar) {
    backdrop.addEventListener('click', function () {
      sidebar.classList.remove('is-open');
      backdrop.hidden = true;
    });
  }

  // Public navigation menu on narrow screens
  var publicMenuToggle = document.querySelector('[data-public-menu-toggle]');
  var publicMenu = document.getElementById('public-mobile-menu');
  if (publicMenuToggle && publicMenu) {
    function closePublicMenu() {
      publicMenu.hidden = true;
      publicMenuToggle.setAttribute('aria-expanded', 'false');
      publicMenuToggle.setAttribute('aria-label', 'Open navigation menu');
    }
    publicMenuToggle.addEventListener('click', function () {
      var isOpen = publicMenuToggle.getAttribute('aria-expanded') === 'true';
      publicMenu.hidden = isOpen;
      publicMenuToggle.setAttribute('aria-expanded', isOpen ? 'false' : 'true');
      publicMenuToggle.setAttribute('aria-label', isOpen ? 'Open navigation menu' : 'Close navigation menu');
    });
    publicMenu.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', closePublicMenu);
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && publicMenuToggle.getAttribute('aria-expanded') === 'true') {
        closePublicMenu();
        publicMenuToggle.focus();
      }
    });
  }

  // Reveal sections on scroll
  var revealSections = document.querySelectorAll('[data-reveal]');
  if (revealSections.length) {
    if (!('IntersectionObserver' in window)) {
      revealSections.forEach(function (el) { el.classList.add('is-visible'); });
    } else {
      var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
          }
        });
      }, { threshold: 0.12, rootMargin: '0px 0px -30px 0px' });
      revealSections.forEach(function (el) { observer.observe(el); });
    }
  }

  // Auto-dismiss flash alerts after 5s
  document.querySelectorAll('[data-auto-dismiss]').forEach(function (el) {
    setTimeout(function () {
      el.style.transition = 'opacity 0.3s ease';
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 300);
    }, 5000);
  });
})();

window.SkillPath = window.SkillPath || {
  getCsrfToken: function () {
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) return meta.getAttribute('content');
    var match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  },
  showToast: function (message, tone) {
    var container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'fixed bottom-6 right-6 z-50 flex flex-col gap-2 max-w-sm';
      document.body.appendChild(container);
    }
    var toast = document.createElement('div');
    var borderClass = tone === 'error' ? 'border-ruby/40 text-ruby' : 'border-primary/40 text-ink';
    toast.className = 'bg-canvas border ' + borderClass + ' rounded-lg px-lg py-md shadow-[0_8px_24px_rgba(0,55,112,0.12)] font-caption text-caption flex items-center gap-sm';
    toast.innerHTML = '<span class="material-symbols-outlined text-[18px] text-primary">check_circle</span><span></span>';
    toast.querySelector('span:last-child').textContent = message;
    container.appendChild(toast);
    setTimeout(function () {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.25s ease';
      setTimeout(function () { toast.remove(); }, 250);
    }, 3500);
  }
};
