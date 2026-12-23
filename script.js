
// MOBILE NAVIGATION MENU

const menuToggle = document.getElementById("menu-toggle");
const navigationLinks = document.getElementById("nav-links");

menuToggle.addEventListener("click", () => {
    const isOpen = navigationLinks.classList.toggle("show");

    menuToggle.textContent = isOpen ? "✕" : "☰";

    menuToggle.setAttribute("aria-expanded", isOpen);

    menuToggle.setAttribute(
        "aria-label",
        isOpen ? "Close navigation menu" : "Open navigation menu"
    );
});

// CLOSE MENU AFTER CLICKING A LINK

navigationLinks.querySelectorAll("a").forEach(link => {
    link.addEventListener("click", () => {
        navigationLinks.classList.remove("show");

        menuToggle.textContent = "☰";

        menuToggle.setAttribute("aria-expanded", "false");

        menuToggle.setAttribute(
            "aria-label",
            "Open navigation menu"
        );
    });
});

// ACTIVE NAVIGATION

const sections = document.querySelectorAll("main section[id]");
const navLinks = document.querySelectorAll(".nav-links a");

function updateActiveNavigation() {
    let currentSection = "home";

    sections.forEach(section => {
        const sectionTop = section.offsetTop - 160;

        if (window.scrollY >= sectionTop) {
            currentSection = section.id;
        }
    });

    navLinks.forEach(link => {
        link.classList.remove("active");

        if (link.getAttribute("href") === "#" + currentSection) {
            link.classList.add("active");
        }
    });
}

window.addEventListener("scroll", updateActiveNavigation);
window.addEventListener("load", updateActiveNavigation);

// DIGITAL BALANCE CHECKLIST

const checkboxes = document.querySelectorAll(
    ".checklist-item input[type='checkbox']"
);

const progressText = document.getElementById("progress-text");
const progressFill = document.getElementById("progress-fill");
const checklistMessage = document.querySelector(".checklist-message");

function updateProgress() {
    const total = checkboxes.length;
    let completed = 0;

    checkboxes.forEach(checkbox => {
        if (checkbox.checked) {
            completed++;
        }
    });

    const percentage = total > 0
        ? (completed / total) * 100
        : 0;

    progressText.textContent =
        completed + " / " + total + " completed";

    progressFill.style.width = percentage + "%";

    if (completed === total) {
        checklistMessage.textContent =
            "Amazing! You've completed all your digital balance habits! 🎉";
    } else if (completed > 0) {
        checklistMessage.textContent =
            "Great progress! Keep building healthy digital habits!";
    } else {
        checklistMessage.textContent =
            "Every small step counts!";
    }
}

checkboxes.forEach(checkbox => {
    checkbox.addEventListener("change", updateProgress);
});

updateProgress();

// BACK TO TOP BUTTON

const backToTop = document.getElementById("back-to-top");

window.addEventListener("scroll", () => {
    if (window.scrollY > 400) {
        backToTop.style.display = "block";
    } else {
        backToTop.style.display = "none";
    }
});

backToTop.addEventListener("click", () => {
    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
});
