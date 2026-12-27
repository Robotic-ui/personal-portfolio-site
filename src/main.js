// ===== STICKY NAVBAR SCROLL EFFECT =====
const navbar = document.querySelector('nav');

const handleNavbarScroll = () => {
    if (window.scrollY > 50) {
        navbar.classList.add('scrolled');
    } else {
        navbar.classList.remove('scrolled');
    }
};

window.addEventListener('scroll', handleNavbarScroll);

// ===== DYNAMIC COPYRIGHT YEAR =====
const yearEl = document.getElementById('year');
if (yearEl) {
    yearEl.textContent = new Date().getFullYear();
}