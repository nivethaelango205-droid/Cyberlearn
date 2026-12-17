/**
 * CyberLearn - Interactive Frontend JavaScript
 * --------------------------------------------
 * Handles:
 * 1. Mobile navigation menu open/close toggle, dropdowns & notification popover.
 * 2. Scroll-reveal entrance animations for sections.
 * 3. Learning track inline lab preview drawers & FAQ accordion.
 * 4. Homepage "Spot the Security Red Flag" Awareness Lab demo.
 * 5. Auth UX: Password visibility toggles, strength bar, match hint, and validation.
 * 6. Learning Hub live search filter & Lesson local study notes / checklist export.
 * 7. Progressive step-by-step Quiz Question stepper submitting via real POST to Flask.
 * 8. Smooth page-fade transition between Auth pages.
 */

document.addEventListener("DOMContentLoaded", () => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // =========================================================================
    // 1. Mobile Navigation Menu, Dropdowns & Notification Popover
    // =========================================================================
    const navToggle = document.getElementById("navToggle");
    const navMenu = document.getElementById("navMenu");

    if (navToggle && navMenu) {
        navToggle.addEventListener("click", () => {
            const isOpen = navMenu.classList.toggle("is-open");
            navToggle.setAttribute("aria-expanded", String(isOpen));
        });

        navMenu.querySelectorAll("a").forEach((link) => {
            link.addEventListener("click", () => {
                navMenu.classList.remove("is-open");
                navToggle.setAttribute("aria-expanded", "false");
            });
        });
    }

    const dropdowns = document.querySelectorAll(".nav-dropdown");
    const notifyBtn = document.getElementById("navNotifyBtn");
    const notifyDrawer = document.getElementById("navNotifyDrawer");

    dropdowns.forEach((dropdown) => {
        const toggleBtn = dropdown.querySelector(".nav-dropdown-toggle");
        if (!toggleBtn) return;

        toggleBtn.addEventListener("click", (event) => {
            event.stopPropagation();
            const isOpen = dropdown.classList.toggle("is-open");
            toggleBtn.setAttribute("aria-expanded", String(isOpen));
            if (notifyDrawer && notifyBtn) {
                notifyDrawer.setAttribute("hidden", "");
                notifyBtn.setAttribute("aria-expanded", "false");
            }

            dropdowns.forEach((other) => {
                if (other !== dropdown) {
                    other.classList.remove("is-open");
                    const otherBtn = other.querySelector(".nav-dropdown-toggle");
                    if (otherBtn) otherBtn.setAttribute("aria-expanded", "false");
                }
            });
        });
    });

    if (notifyBtn && notifyDrawer) {
        notifyBtn.addEventListener("click", (event) => {
            event.stopPropagation();
            const isHidden = notifyDrawer.hasAttribute("hidden");
            if (isHidden) {
                notifyDrawer.removeAttribute("hidden");
                notifyBtn.setAttribute("aria-expanded", "true");
            } else {
                notifyDrawer.setAttribute("hidden", "");
                notifyBtn.setAttribute("aria-expanded", "false");
            }
            dropdowns.forEach((dropdown) => {
                dropdown.classList.remove("is-open");
                const toggleBtn = dropdown.querySelector(".nav-dropdown-toggle");
                if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "false");
            });
        });

        notifyDrawer.addEventListener("click", (event) => event.stopPropagation());
    }

    document.addEventListener("click", () => {
        dropdowns.forEach((dropdown) => {
            dropdown.classList.remove("is-open");
            const toggleBtn = dropdown.querySelector(".nav-dropdown-toggle");
            if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "false");
        });
        if (notifyDrawer && notifyBtn) {
            notifyDrawer.setAttribute("hidden", "");
            notifyBtn.setAttribute("aria-expanded", "false");
        }
    });

    // Global keyboard shortcut "/" focuses navbar search when not typing in an input
    const navSearchInput = document.getElementById("navGlobalSearch");
    document.addEventListener("keydown", (event) => {
        if (
            event.key === "/" &&
            navSearchInput &&
            document.activeElement &&
            !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)
        ) {
            event.preventDefault();
            navSearchInput.focus();
        }
    });

    // =========================================================================
    // 2. Subtle Scroll-Reveal Animations
    // =========================================================================
    const revealItems = document.querySelectorAll(".reveal-on-scroll");
    if (revealItems.length && "IntersectionObserver" in window && !prefersReducedMotion) {
        document.body.classList.add("reveal-ready");
        const observer = new IntersectionObserver(
            (entries, obs) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add("is-visible");
                        obs.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.1 }
        );

        revealItems.forEach((el) => {
            if (!el.classList.contains("is-visible")) {
                observer.observe(el);
            }
        });
    }

    // =========================================================================
    // 3. Learning Track Preview Drawers & FAQ Accordion
    // =========================================================================
    document.querySelectorAll(".btn-track-preview").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.dataset.previewTarget;
            const drawer = document.getElementById(targetId);
            if (!drawer) return;

            const isHidden = drawer.hasAttribute("hidden");
            if (isHidden) {
                drawer.removeAttribute("hidden");
                btn.textContent = "Hide Lab Details";
                btn.setAttribute("aria-expanded", "true");
            } else {
                drawer.setAttribute("hidden", "");
                btn.textContent = "Preview Lab Details";
                btn.setAttribute("aria-expanded", "false");
            }
        });
    });

    document.querySelectorAll(".faq-trigger").forEach((trigger) => {
        trigger.addEventListener("click", () => {
            const panelId = trigger.getAttribute("aria-controls");
            const panel = panelId ? document.getElementById(panelId) : null;
            if (!panel) return;
            const isHidden = panel.hasAttribute("hidden");
            if (isHidden) {
                panel.removeAttribute("hidden");
                trigger.setAttribute("aria-expanded", "true");
            } else {
                panel.setAttribute("hidden", "");
                trigger.setAttribute("aria-expanded", "false");
            }
        });
    });

    // =========================================================================
    // 4. Homepage Fictional "Spot the Security Red Flag" Awareness Lab
    // =========================================================================
    const scenarios = [
        {
            tag: "SCENARIO 01 • FICTIONAL",
            title: 'Urgent Password Reset from "ApexCloud"',
            promptHTML:
                'You receive a message claiming your fictional ApexCloud student account will be deleted in 2 hours unless you log in at: <code>https://apexcloud-security-check.example/login</code>',
            riskyBtn: "Click & Sign In",
            safeBtn: "Inspect Domain & Open Official App",
            riskyFeedback:
                "Watch out! Attackers use urgency ('2 hours left') and lookalike domains (apexcloud-security-check.example) to steal passwords.",
            safeFeedback:
                "Great defense! Never trust urgent login links in messages. Manually open the official app or bookmark instead.",
        },
        {
            tag: "SCENARIO 02 • FICTIONAL",
            title: "Unexpected 2FA Approval Request",
            promptHTML:
                'While watching a movie, your phone buzzes with 4 back-to-back Multi-Factor Authentication (MFA) approval popups for your fictional <code>NovaBank</code> account.',
            riskyBtn: "Tap 'Approve' to Stop Alerts",
            safeBtn: "Deny Request & Change Password",
            riskyFeedback:
                "That is called MFA Fatigue! Tapping Approve lets an attacker who already guessed your password straight into your account.",
            safeFeedback:
                "Smart move! Repeated unexpected MFA prompts mean someone likely has your password. Deny the request and update your password immediately.",
        },
        {
            tag: "SCENARIO 03 • FICTIONAL",
            title: "Free Open Campus Cafe Wi-Fi",
            promptHTML:
                'You connect to an unencrypted network named <code>Cafe_Free_Guest_5G</code> and want to check your fictional university grade portal.',
            riskyBtn: "Log In Over Plain HTTP",
            safeBtn: "Verify HTTPS & Use Trusted Network",
            riskyFeedback:
                "Risky choice! On open public Wi-Fi without encryption (HTTPS), attackers on the same network can intercept unencrypted traffic.",
            safeFeedback:
                "Well done! Always look for HTTPS (padlock), avoid sensitive logins on unknown open Wi-Fi, or use mobile data / a trusted VPN.",
        },
        {
            tag: "SCENARIO 04 • FICTIONAL",
            title: "Pop-Up Browser Update Warning",
            promptHTML:
                'While reading an article, a full-screen banner claims your browser is infected and prompts you to download <code>SecurityPatch_Setup.exe</code> from <code>browser-fix-now.example</code>.',
            riskyBtn: "Download & Run Installer",
            safeBtn: "Close Tab & Check Official Settings",
            riskyFeedback:
                "Dangerous! Fake update pop-ups are a classic social engineering trick used to sneak malware onto devices.",
            safeFeedback:
                "Nice catch! Legitimate browsers update automatically inside their official settings menu—never via random website pop-ups.",
        },
    ];

    let activeIndex = 0;
    const scenarioResults = {};

    const tabButtons = document.querySelectorAll(".tab-btn");
    const scenarioTag = document.getElementById("scenarioTag");
    const scenarioTitle = document.getElementById("scenarioTitle");
    const scenarioPrompt = document.getElementById("scenarioPrompt");
    const btnTrust = document.getElementById("btnTrust");
    const btnVerify = document.getElementById("btnVerify");
    const scenarioFeedback = document.getElementById("scenarioFeedback");
    const labScorePill = document.getElementById("labScorePill");
    const btnResetLab = document.getElementById("btnResetLab");

    function updateScoreUI() {
        const safeCount = Object.values(scenarioResults).filter((val) => val === true).length;
        const answeredCount = Object.keys(scenarioResults).length;

        if (labScorePill) {
            labScorePill.textContent = `Score: ${safeCount} / ${scenarios.length}`;
        }
        if (btnResetLab) {
            if (answeredCount > 0) {
                btnResetLab.removeAttribute("hidden");
            } else {
                btnResetLab.setAttribute("hidden", "");
            }
        }

        tabButtons.forEach((btn, idx) => {
            btn.classList.remove("is-answered-safe", "is-answered-risk");
            if (scenarioResults[idx] === true) {
                btn.classList.add("is-answered-safe");
            } else if (scenarioResults[idx] === false) {
                btn.classList.add("is-answered-risk");
            }
        });
    }

    function showFeedback(isSafe) {
        scenarioResults[activeIndex] = isSafe;
        const current = scenarios[activeIndex];
        scenarioFeedback.className = isSafe
            ? "feedback-box is-safe"
            : "feedback-box is-risk";

        const heading = isSafe ? "Good Security Instinct" : "Security Red Flag";
        const headingClass = isSafe ? "safe" : "risk";
        const message = isSafe ? current.safeFeedback : current.riskyFeedback;

        scenarioFeedback.innerHTML = `
            <h4 class="feedback-heading ${headingClass}">${heading}</h4>
            <p class="feedback-text">${message}</p>
        `;
        updateScoreUI();
    }

    function renderScenario(index) {
        activeIndex = index;
        const current = scenarios[index];

        scenarioTag.textContent = current.tag;
        scenarioTitle.textContent = current.title;
        scenarioPrompt.innerHTML = current.promptHTML;
        btnTrust.textContent = current.riskyBtn;
        btnVerify.textContent = current.safeBtn;

        if (activeIndex in scenarioResults) {
            showFeedback(scenarioResults[activeIndex]);
        } else {
            scenarioFeedback.className = "feedback-box";
            scenarioFeedback.innerHTML =
                '<p class="feedback-placeholder">Choose an action on the left to see immediate security feedback.</p>';
        }

        tabButtons.forEach((btn, idx) => {
            const isSelected = idx === index;
            btn.classList.toggle("active", isSelected);
            btn.setAttribute("aria-selected", String(isSelected));
        });
    }

    if (tabButtons.length && btnTrust && btnVerify && scenarioFeedback) {
        tabButtons.forEach((btn) => {
            btn.addEventListener("click", () => {
                renderScenario(Number(btn.dataset.scenario));
            });
        });

        btnTrust.addEventListener("click", () => showFeedback(false));
        btnVerify.addEventListener("click", () => showFeedback(true));

        if (btnResetLab) {
            btnResetLab.addEventListener("click", () => {
                Object.keys(scenarioResults).forEach((key) => delete scenarioResults[key]);
                updateScoreUI();
                renderScenario(0);
            });
        }
    }

    // =========================================================================
    // 5. Auth & Profile Form UX (Visibility, Strength Bar, Match, Validation)
    // =========================================================================
    document.querySelectorAll(".toggle-password").forEach((toggleBtn) => {
        toggleBtn.addEventListener("click", () => {
            const targetInput = document.getElementById(toggleBtn.dataset.target);
            if (!targetInput) return;

            const showPlain = targetInput.type === "password";
            targetInput.type = showPlain ? "text" : "password";
            toggleBtn.textContent = showPlain ? "Hide" : "Show";
            toggleBtn.setAttribute("aria-label", showPlain ? "Hide password" : "Show password");
        });
    });

    const passwordInput = document.getElementById("password");
    const confirmInput = document.getElementById("confirm_password");
    const matchHint = document.getElementById("passwordMatchHint");

    if (passwordInput && confirmInput && matchHint) {
        const updateMatchHint = () => {
            if (!confirmInput.value) {
                matchHint.textContent = "";
                matchHint.className = "field-hint";
                return;
            }
            if (passwordInput.value === confirmInput.value) {
                matchHint.textContent = "Passwords match.";
                matchHint.className = "field-hint match-ok";
            } else {
                matchHint.textContent = "Passwords do not match yet.";
                matchHint.className = "field-hint match-bad";
            }
        };

        passwordInput.addEventListener("input", updateMatchHint);
        confirmInput.addEventListener("input", updateMatchHint);
    }

    const strengthBars = document.querySelectorAll("#passwordStrengthWrap .strength-bar");
    const strengthLabel = document.getElementById("passwordStrengthLabel");
    if (passwordInput && strengthBars.length && strengthLabel) {
        const updateStrength = () => {
            const val = passwordInput.value;
            let score = 0;
            if (val.length >= 8) score += 1;
            if (/[A-Za-z]/.test(val) && /\d/.test(val)) score += 1;
            if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score += 1;
            if (/[^A-Za-z0-9]/.test(val) || val.length >= 12) score += 1;

            const labels = [
                "Strength: Enter password",
                "Strength: Weak",
                "Strength: Fair",
                "Strength: Good",
                "Strength: Strong",
            ];
            const classes = ["", "lvl-1", "lvl-2", "lvl-3", "lvl-4"];
            const level = val.length === 0 ? 0 : Math.max(1, score);
            strengthLabel.textContent = labels[level];
            strengthBars.forEach((bar, idx) => {
                bar.className = "strength-bar";
                if (idx < level) bar.classList.add(classes[level]);
            });
        };

        passwordInput.addEventListener("input", updateStrength);
        updateStrength();
    }

    const forgotBtn = document.getElementById("forgotPasswordBtn");
    const forgotNotice = document.getElementById("forgotPasswordNotice");
    if (forgotBtn && forgotNotice) {
        forgotBtn.addEventListener("click", () => {
            if (forgotNotice.hasAttribute("hidden")) {
                forgotNotice.removeAttribute("hidden");
            } else {
                forgotNotice.setAttribute("hidden", "");
            }
        });
    }

    const loginForm = document.getElementById("loginForm");
    if (loginForm) {
        loginForm.addEventListener("submit", (event) => {
            const emailEl = document.getElementById("email");
            const passEl = document.getElementById("password");
            const emailErr = document.getElementById("loginEmailError");
            const passErr = document.getElementById("loginPasswordError");
            let valid = true;

            if (emailErr) emailErr.setAttribute("hidden", "");
            if (passErr) passErr.setAttribute("hidden", "");

            const emailVal = emailEl ? emailEl.value.trim() : "";
            if (!emailVal || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailVal)) {
                if (emailErr) {
                    emailErr.textContent = "Please enter a valid email address.";
                    emailErr.removeAttribute("hidden");
                }
                if (emailEl) emailEl.classList.add("is-invalid");
                valid = false;
            } else if (emailEl) {
                emailEl.classList.remove("is-invalid");
            }

            if (!passEl || !passEl.value) {
                if (passErr) {
                    passErr.textContent = "Password is required.";
                    passErr.removeAttribute("hidden");
                }
                if (passEl) passEl.classList.add("is-invalid");
                valid = false;
            } else if (passEl) {
                passEl.classList.remove("is-invalid");
            }

            if (!valid) event.preventDefault();
        });
    }

    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        registerForm.addEventListener("submit", (event) => {
            const checks = [
                { el: document.getElementById("full_name"), test: (v) => v.trim().length >= 2, msg: "Full name must be at least 2 characters." },
                { el: document.getElementById("email"), test: (v) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.trim()), msg: "Please enter a valid email address." },
                { el: document.getElementById("college_name"), test: (v) => !v.trim() || v.trim().length >= 2, msg: "College name must be at least 2 characters." },
                { el: document.getElementById("department"), test: (v) => !v.trim() || v.trim().length >= 2, msg: "Department must be at least 2 characters." },
                { el: document.getElementById("password"), test: (v) => v.length >= 8 && /[A-Za-z]/.test(v) && /\d/.test(v), msg: "Password must be 8+ chars with at least one letter and one number." },
                { el: document.getElementById("confirm_password"), test: (v) => v.length > 0 && v === (document.getElementById("password")?.value || ""), msg: "Passwords do not match." },
            ];

            let allValid = true;
            registerForm.querySelectorAll(".js-client-error").forEach((n) => n.remove());

            checks.forEach((item) => {
                if (!item.el) return;
                if (!item.test(item.el.value)) {
                    allValid = false;
                    item.el.classList.add("is-invalid");
                    const errP = document.createElement("p");
                    errP.className = "field-error js-client-error";
                    errP.setAttribute("role", "alert");
                    errP.textContent = item.msg;
                    item.el.closest(".form-group")?.appendChild(errP);
                } else {
                    item.el.classList.remove("is-invalid");
                }
            });

            if (!allValid) event.preventDefault();
        });
    }

    const profileForm = document.getElementById("profileEditForm");
    if (profileForm) {
        profileForm.addEventListener("submit", (event) => {
            const fullName = document.getElementById("edit_full_name").value.trim();
            const college = document.getElementById("edit_college").value.trim();
            const dept = document.getElementById("edit_department").value.trim();
            const year = document.getElementById("edit_year").value.trim();
            const errEl = document.getElementById("profileEditError");

            errEl.setAttribute("hidden", "");
            if (fullName.length < 2 || college.length < 2 || dept.length < 2 || !year) {
                event.preventDefault();
                errEl.textContent = "Please enter a valid Full Name, College Name, Department, and Year of Study.";
                errEl.removeAttribute("hidden");
            }
        });
    }

    // =========================================================================
    // 6. Learning Hub Search & Lesson Study Notes / Summary Download
    // =========================================================================
    const lessonSearchInput = document.getElementById("lessonSearchInput");
    const lessonCards = document.querySelectorAll("#lessonsGrid .lesson-card");
    const lessonSearchEmpty = document.getElementById("lessonSearchEmpty");

    if (lessonSearchInput && lessonCards.length) {
        const applyLessonFilter = () => {
            const query = lessonSearchInput.value.trim().toLowerCase();
            let visibleCount = 0;

            lessonCards.forEach((card) => {
                const title = card.dataset.lessonTitle || "";
                const topic = card.dataset.lessonTopic || "";
                const matches = !query || title.includes(query) || topic.includes(query);
                card.style.display = matches ? "" : "none";
                if (matches) visibleCount += 1;
            });

            if (lessonSearchEmpty) {
                if (visibleCount === 0) {
                    lessonSearchEmpty.removeAttribute("hidden");
                } else {
                    lessonSearchEmpty.setAttribute("hidden", "");
                }
            }
        };

        lessonSearchInput.addEventListener("input", applyLessonFilter);
        if (lessonSearchInput.value.trim()) applyLessonFilter();
    }

    const lessonNotesEl = document.getElementById("lessonStudyNotes");
    const lessonNotesStatus = document.getElementById("lessonNotesStatus");
    if (lessonNotesEl) {
        const lessonKey = `cyberlearn_notes_${lessonNotesEl.dataset.lessonId || "0"}`;
        try {
            const saved = localStorage.getItem(lessonKey);
            if (saved !== null) lessonNotesEl.value = saved;
            lessonNotesEl.addEventListener("input", () => {
                localStorage.setItem(lessonKey, lessonNotesEl.value);
                if (lessonNotesStatus) {
                    lessonNotesStatus.textContent = "Saved locally in your browser";
                }
            });
        } catch (_err) {
            // Storage disabled in restricted browser contexts; fail silently.
        }
    }

    const downloadChecklistBtn = document.getElementById("downloadLessonSummaryBtn");
    if (downloadChecklistBtn) {
        downloadChecklistBtn.addEventListener("click", () => {
            const title = downloadChecklistBtn.dataset.lessonTitle || "CyberLearn-Lesson";
            const summaryText = downloadChecklistBtn.dataset.summaryText || title;
            const blob = new Blob([summaryText], { type: "text/plain;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const anchor = document.createElement("a");
            anchor.href = url;
            anchor.download = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-checklist.txt`;
            document.body.appendChild(anchor);
            anchor.click();
            document.body.removeChild(anchor);
            URL.revokeObjectURL(url);
        });
    }

    // =========================================================================
    // 7. Progressive Step-by-Step Quiz Stepper (Submits Real POST to Server)
    // =========================================================================
    const quizForm = document.getElementById("quizStepperForm");
    if (quizForm) {
        const stepCards = Array.from(quizForm.querySelectorAll(".quiz-step-card"));
        const headerBar = document.getElementById("quizStepperHeader");
        const progressWrap = document.getElementById("quizStepperProgress");
        const stepCounter = document.getElementById("quizStepCounter");
        const answeredCounter = document.getElementById("quizAnsweredCounter");
        const progressFill = document.getElementById("quizProgressFill");
        const prevBtn = document.getElementById("quizPrevBtn");
        const nextBtn = document.getElementById("quizNextBtn");
        const validationErr = document.getElementById("quizValidationError");

        if (stepCards.length > 1) {
            let currentStep = 0;
            headerBar?.removeAttribute("hidden");
            progressWrap?.removeAttribute("hidden");
            prevBtn?.removeAttribute("hidden");
            nextBtn?.removeAttribute("hidden");

            const countAnswered = () =>
                stepCards.filter((card) => Boolean(card.querySelector('input[type="radio"]:checked'))).length;

            const updateStepper = () => {
                stepCards.forEach((card, idx) => {
                    card.style.display = idx === currentStep ? "" : "none";
                });
                const answered = countAnswered();
                if (stepCounter) stepCounter.textContent = `Question ${currentStep + 1} of ${stepCards.length}`;
                if (answeredCounter) answeredCounter.textContent = `${answered} / ${stepCards.length} answered`;
                if (progressFill) progressFill.style.width = `${Math.round(((currentStep + 1) / stepCards.length) * 100)}%`;
                if (prevBtn) prevBtn.disabled = currentStep === 0;
                if (nextBtn) nextBtn.disabled = currentStep + 1 >= stepCards.length;
                validationErr?.setAttribute("hidden", "");
            };

            prevBtn?.addEventListener("click", () => {
                if (currentStep > 0) {
                    currentStep -= 1;
                    updateStepper();
                }
            });

            nextBtn?.addEventListener("click", () => {
                if (currentStep + 1 < stepCards.length) {
                    currentStep += 1;
                    updateStepper();
                }
            });

            quizForm.querySelectorAll('input[type="radio"]').forEach((radio) => {
                radio.addEventListener("change", () => {
                    if (answeredCounter) {
                        answeredCounter.textContent = `${countAnswered()} / ${stepCards.length} answered`;
                    }
                    validationErr?.setAttribute("hidden", "");
                });
            });

            quizForm.addEventListener("submit", (event) => {
                const missingIdx = stepCards.findIndex(
                    (card) => !card.querySelector('input[type="radio"]:checked')
                );
                if (missingIdx !== -1) {
                    event.preventDefault();
                    currentStep = missingIdx;
                    updateStepper();
                    if (validationErr) {
                        validationErr.textContent = `Please answer Question ${missingIdx + 1} before submitting.`;
                        validationErr.removeAttribute("hidden");
                    }
                }
            });

            updateStepper();
        }
    }

    // =========================================================================
    // 8. Smooth Transition Between Auth Pages
    // =========================================================================
    const transitionTarget = document.querySelector(".page-transition-target");

    if (transitionTarget && !prefersReducedMotion) {
        document.querySelectorAll('a[data-auth-transition="true"]').forEach((link) => {
            link.addEventListener("click", (event) => {
                if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                const dest = link.getAttribute("href");
                transitionTarget.classList.add("is-transitioning-out");
                setTimeout(() => {
                    window.location.href = dest;
                }, 180);
            });
        });
    }

    // =========================================================================
    // 9. Cybersecurity Domain: Password Strength Checker & Practice Zone Labs
    // =========================================================================
    // Educational Password Strength Checker (Strictly browser memory only; never saved/sent)
    const eduPwInput = document.getElementById("eduPasswordCheckerInput");
    const eduPwBar = document.getElementById("eduPwBar");
    const eduPwFeedback = document.getElementById("eduPwFeedback");

    if (eduPwInput && eduPwBar && eduPwFeedback) {
        const commonSamples = ["password", "123456", "qwerty", "admin", "summer", "winter", "campus", "welcome"];
        eduPwInput.addEventListener("input", () => {
            const val = eduPwInput.value;
            if (!val) {
                eduPwBar.style.width = "0%";
                eduPwFeedback.textContent = "Enter a sample passphrase above to inspect length, variety, and pattern safety.";
                return;
            }
            let pts = 0;
            const tips = [];
            if (val.length >= 8) pts += 20; else tips.push("use 14+ characters");
            if (val.length >= 14) pts += 25;
            if (/[a-z]/.test(val) && /[A-Z]/.test(val)) pts += 15; else tips.push("mix upper & lowercase");
            if (/\d/.test(val)) pts += 15; else tips.push("include digits");
            if (/[^A-Za-z0-9]/.test(val)) pts += 15; else tips.push("include symbols");

            const lower = val.toLowerCase();
            const hasCommon = commonSamples.some((w) => lower.includes(w));
            if (hasCommon && val.length < 14) {
                pts = Math.min(pts, 40);
                tips.push("avoid predictable short dictionary patterns");
            } else if (!hasCommon) {
                pts += 10;
            }

            pts = Math.min(100, pts);
            eduPwBar.style.width = `${pts}%`;
            const tier = pts >= 85 ? "Strong Passphrase" : pts >= 55 ? "Moderate" : "Weak";
            eduPwFeedback.textContent = `${tier} (${pts}/100) — Length: ${val.length} chars${tips.length ? " | Tip: " + tips.join(", ") : " | Great length & character diversity!"}`;
        });
    }

    // Helper for Interactive Card Selection Activities (Phishing, Habits, Network, Scenarios)
    function wireQuizActivity(cardSelector, btnSelector, scoreElId, labelOk, labelNo, attrReason) {
        const cards = document.querySelectorAll(cardSelector);
        const scoreEl = document.getElementById(scoreElId);
        if (!cards.length) return;
        const answers = new Map();

        cards.forEach((card, idx) => {
            const correct = card.dataset.correct;
            const reason = card.dataset[attrReason] || "";
            const fb = card.querySelector(".pz-feedback");
            card.querySelectorAll(btnSelector).forEach((btn) => {
                btn.addEventListener("click", () => {
                    const guess = btn.dataset.guess;
                    const ok = guess === correct;
                    answers.set(idx, ok);
                    card.classList.remove("result-correct", "result-wrong");
                    card.classList.add(ok ? "result-correct" : "result-wrong");
                    if (fb) {
                        fb.textContent = `${ok ? labelOk : labelNo} ${reason}`;
                        fb.removeAttribute("hidden");
                    }
                    if (scoreEl) {
                        const rightCount = Array.from(answers.values()).filter(Boolean).length;
                        scoreEl.textContent = `Score: ${rightCount} / ${cards.length}`;
                    }
                });
            });
        });
    }

    wireQuizActivity("[data-pz-phish-card]", ".pz-phish-btn", "pzPhishScore", "[Correct]", "[Check Clues]", "clues");
    wireQuizActivity("[data-pz-habit-card]", ".pz-habit-btn", "pzHabitScore", "[Secure Match]", "[Watch Out]", "reason");
    wireQuizActivity("[data-pz-net-card]", ".pz-net-btn", "pzNetScore", "[Correct]", "[Try Again]", "reason");
    wireQuizActivity("[data-pz-scen-card]", ".pz-scen-btn", "pzScenScore", "[Safest Response]", "[Risky Choice]", "reason");

    // Activity 5: Local Educational Encryption Shift & SHA-256 Hashing Demo
    const cryptoInput = document.getElementById("cryptoDemoInput");
    const cryptoShift = document.getElementById("cryptoShiftKey");
    const btnEncrypt = document.getElementById("btnRunEncrypt");
    const btnDecrypt = document.getElementById("btnRunDecrypt");
    const outCipher = document.getElementById("cryptoCipherOut");
    const outPlain = document.getElementById("cryptoPlainOut");
    const outHash = document.getElementById("cryptoHashOut");

    const caesarShift = (text, shift) =>
        Array.from(text)
            .map((ch) => {
                const code = ch.charCodeAt(0);
                if (code >= 65 && code <= 90) {
                    return String.fromCharCode(((code - 65 + shift + 26) % 26) + 65);
                }
                if (code >= 97 && code <= 122) {
                    return String.fromCharCode(((code - 97 + shift + 26) % 26) + 97);
                }
                return ch;
            })
            .join("");

    async function runCryptoDemo() {
        if (!cryptoInput || !outCipher || !outHash) return;
        const msg = cryptoInput.value || "";
        const shift = Math.max(1, Math.min(25, Number(cryptoShift?.value || 5)));
        const encrypted = caesarShift(msg, shift);
        outCipher.textContent = encrypted || "—";
        if (outPlain) outPlain.textContent = "(click Decrypt Ciphertext)";

        if (window.crypto?.subtle) {
            const bytes = new TextEncoder().encode(msg);
            const digest = await window.crypto.subtle.digest("SHA-256", bytes);
            outHash.textContent = Array.from(new Uint8Array(digest))
                .map((b) => b.toString(16).padStart(2, "0"))
                .join("");
        } else {
            outHash.textContent = "Web Crypto API unavailable in this browser context";
        }
    }

    if (btnEncrypt) {
        btnEncrypt.addEventListener("click", runCryptoDemo);
        runCryptoDemo();
    }
    if (btnDecrypt && outCipher && outPlain) {
        btnDecrypt.addEventListener("click", () => {
            const shift = Math.max(1, Math.min(25, Number(cryptoShift?.value || 5)));
            const cipher = outCipher.textContent || "";
            if (cipher && cipher !== "—") {
                outPlain.textContent = caesarShift(cipher, -shift);
            }
        });
    }

    // =========================================================================
    // 10. Homepage Animated Counters & Gentle Hero Parallax
    // =========================================================================
    const counterNodes = document.querySelectorAll("[data-count-target]");
    if (counterNodes.length) {
        const animateCounter = (el) => {
            if (el.dataset.counted === "true") return;
            el.dataset.counted = "true";
            const target = Number(el.dataset.countTarget || 0);
            const suffix = el.dataset.countSuffix || "";
            if (prefersReducedMotion || target <= 0) {
                el.textContent = `${target}${suffix}`;
                return;
            }
            const durationMs = 900;
            const start = performance.now();
            const step = (now) => {
                const progress = Math.min(1, (now - start) / durationMs);
                const eased = 1 - Math.pow(1 - progress, 3);
                el.textContent = `${Math.round(target * eased)}${suffix}`;
                if (progress < 1) {
                    requestAnimationFrame(step);
                } else {
                    el.textContent = `${target}${suffix}`;
                }
            };
            requestAnimationFrame(step);
        };

        if ("IntersectionObserver" in window && !prefersReducedMotion) {
            const countObs = new IntersectionObserver(
                (entries, obs) => {
                    entries.forEach((entry) => {
                        if (entry.isIntersecting) {
                            animateCounter(entry.target);
                            obs.unobserve(entry.target);
                        }
                    });
                },
                { threshold: 0.25 }
            );
            counterNodes.forEach((node) => countObs.observe(node));
        } else {
            counterNodes.forEach(animateCounter);
        }
    }

    const parallaxStage = document.querySelector("[data-parallax-stage] .holo-stage");
    if (parallaxStage && !prefersReducedMotion) {
        const heroWrap = parallaxStage.closest(".hero-surface");
        heroWrap?.addEventListener("mousemove", (evt) => {
            const rect = heroWrap.getBoundingClientRect();
            const dx = ((evt.clientX - rect.left) / rect.width - 0.5) * 8;
            const dy = ((evt.clientY - rect.top) / rect.height - 0.5) * 6;
            parallaxStage.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
        });
        heroWrap?.addEventListener("mouseleave", () => {
            parallaxStage.style.transform = "translate3d(0, 0, 0)";
        });
    }
});
