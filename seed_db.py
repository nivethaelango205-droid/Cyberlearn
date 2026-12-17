"""
CyberLearn - Database Seed Script
---------------------------------
Populates PostgreSQL with:
- 8 Cyber Safety Learning Hub lessons (Beginner & Intermediate)
- 24 multiple-choice QuizQuestions (3 per lesson) with explanations

Safe to run multiple times (`python seed_db.py`): checks for existing
lessons by title and existing questions by (lesson_id, question) so it
never inserts duplicate records.
"""

import json
from sqlalchemy.exc import SQLAlchemyError

from models import (
    AwarenessActivity,
    BeginnerStudyMaterial,
    Course,
    Lesson,
    PlatformSetting,
    Quiz,
    QuizQuestion,
    StudyMaterial,
    db,
)
from beginner_materials_data import BEGINNER_STUDY_MATERIALS_DATA


COURSES_SEED_DATA = [
    {
        "title": "Cybersecurity Foundations",
        "slug": "cybersecurity-foundations",
        "category": "Core Security",
        "level": "Beginner",
        "description": "Core concepts including the CIA Triad, digital hygiene, and everyday personal data defense.",
        "thumbnail_url": "/static/images/hero-edtech-platform.svg",
        "topics": ["Cybersecurity Basics", "Data Privacy & Protection"],
        "sort_order": 1,
    },
    {
        "title": "Phishing & Online Fraud Defense",
        "slug": "phishing-fraud-defense",
        "category": "Threat Awareness",
        "level": "Beginner",
        "description": "Learn to spot spoofed domains, urgency scams, smishing, and digital payment traps safely.",
        "thumbnail_url": "/static/images/login-cyber-shield.svg",
        "topics": ["Phishing & Social Engineering", "Digital Fraud Prevention"],
        "sort_order": 2,
    },
    {
        "title": "Account & Password Security",
        "slug": "account-password-security",
        "category": "Identity & Access",
        "level": "Beginner",
        "description": "Master passphrases, password managers, multi-factor authentication (2FA/MFA), and anti-takeover habits.",
        "thumbnail_url": "/static/images/register-cyber-tunnel.svg",
        "topics": ["Password & Auth Security", "Multi-Factor Authentication"],
        "sort_order": 3,
    },
    {
        "title": "Safe Browsing & Privacy Protection",
        "slug": "safe-browsing-privacy",
        "category": "Network & Privacy",
        "level": "Intermediate",
        "description": "Secure your social media profiles, verify HTTPS connections, and harden browser privacy.",
        "thumbnail_url": "/static/images/hero-edtech-platform.svg",
        "topics": ["Social Media Privacy", "Network & Web Browsing"],
        "sort_order": 4,
    },
]

STUDY_MATERIALS_SEED_DATA = [
    {
        "title": "CIA Triad & Digital Hygiene Cheat Sheet",
        "material_type": "Cheat Sheet",
        "course_slug": "cybersecurity-foundations",
        "description": "Quick student reference covering Confidentiality, Integrity, Availability, device locking, and backups.",
        "content_text": (
            "CYBERLEARN STUDY CHEAT SHEET: CIA TRIAD & DIGITAL HYGIENE\n\n"
            "1. Confidentiality: Keep private files, passwords, and messages hidden from unauthorized viewers.\n"
            "2. Integrity: Ensure data cannot be altered silently by attackers or malicious scripts.\n"
            "3. Availability: Keep systems, notes, and services accessible via updates and offline backups.\n"
            "4. Daily Campus Habits: Lock screens when stepping away, update OS/browsers promptly, apply least privilege."
        ),
    },
    {
        "title": "Phishing Red Flags & Online Fraud Checklist",
        "material_type": "Checklist",
        "course_slug": "phishing-fraud-defense",
        "description": "Step-by-step verification guide for spotting lookalike domains, fake delivery SMS, and prize scams.",
        "content_text": (
            "CYBERLEARN VERIFICATION CHECKLIST: PHISHING & FRAUD\n\n"
            "[ ] Inspect the actual domain after '@' and in any embedded URL before clicking.\n"
            "[ ] Pause on artificial urgency ('Closes in 2 hours', 'Account suspended immediately').\n"
            "[ ] Never reply with banking PINs, OTP codes, or gift card numbers.\n"
            "[ ] Open official portals via saved bookmarks rather than email/SMS login buttons."
        ),
    },
    {
        "title": "Passphrases, Password Managers & 2FA Handbook",
        "material_type": "Study Guide",
        "course_slug": "account-password-security",
        "description": "Practical guide to building 14+ character unique passphrases and configuring authenticator apps.",
        "content_text": (
            "CYBERLEARN STUDY GUIDE: PASSWORD & MFA DEFENSE\n\n"
            "1. Replace short predictable passwords with unique 4+ random-word passphrases (14+ characters).\n"
            "2. Never reuse the same password between college portals, email, banking, and gaming sites.\n"
            "3. Prefer app-based TOTP authenticators or hardware security keys over SMS OTP when available.\n"
            "4. Reject unexpected MFA push notifications immediately (MFA fatigue defense)."
        ),
    },
    {
        "title": "Safe Campus Browsing & Social Privacy Reference",
        "material_type": "Reference",
        "course_slug": "safe-browsing-privacy",
        "description": "Checklist for HTTPS checks, open public Wi-Fi hygiene, and locking down social media visibility.",
        "content_text": (
            "CYBERLEARN REFERENCE: SAFE BROWSING & PRIVACY\n\n"
            "1. Verify HTTPS padlock and exact hostname on every login form.\n"
            "2. Avoid sensitive banking or grade-portal logins over untrusted open public Wi-Fi without VPN.\n"
            "3. Audit social media privacy settings: limit birthdates, ID photos, and location sharing.\n"
            "4. Never download browser updates from pop-up banners; update through official browser settings."
        ),
    },
]


LESSONS_DATA = [
    {
        "title": "Introduction to Cybersecurity",
        "topic": "Cybersecurity Basics",
        "difficulty": "Beginner",
        "duration": "10 min",
        "description": (
            "Understand what cybersecurity means, the CIA Triad, and why everyday "
            "digital habits protect both personal and campus accounts."
        ),
        "sections": {
            "introduction": (
                "Cybersecurity is the practice of protecting computers, smartphones, "
                "accounts, and data from unauthorized access, theft, or damage."
            ),
            "objectives": [
                "Define cybersecurity and explain why it matters for college students.",
                "Identify the three pillars of the CIA Triad: Confidentiality, Integrity, and Availability.",
                "Adopt basic daily device-locking and update habits.",
            ],
            "explanation": (
                "Security professionals often describe protection using the CIA Triad: "
                "Confidentiality (keeping private data secret), Integrity (preventing "
                "unauthorized edits), and Availability (keeping systems online when needed). "
                "Most incidents happen not because of movie-style hacking, but because of "
                "simple oversights like reused passwords or unverified links."
            ),
            "examples": [
                "Fictional Example: A student at Nova College leaves a shared lab computer signed into their portal, allowing the next person to view their grades (a Confidentiality issue).",
                "Fictional Example: Outdated campus club software misses a security patch, letting an automated bot deface the public event page (an Integrity issue).",
            ],
            "safety_tips": [
                "Keep your operating system, browser, and apps updated.",
                "Lock your laptop or phone whenever you step away.",
                "Use separate, strong passwords for important accounts.",
            ],
            "key_points": [
                "Cybersecurity protects people, data, and devices.",
                "The CIA Triad stands for Confidentiality, Integrity, and Availability.",
                "Small daily habits prevent most common account compromises.",
            ],
        },
        "questions": [
            {
                "question": "What do the three letters in the CIA Triad stand for in cybersecurity?",
                "option_a": "Control, Internet, Access",
                "option_b": "Confidentiality, Integrity, Availability",
                "option_c": "Cyber, Identity, Authentication",
                "option_d": "Coding, Inspection, Auditing",
                "correct_answer": "B",
                "explanation": "The CIA Triad stands for Confidentiality, Integrity, and Availability—the core goals of information security.",
            },
            {
                "question": "Keeping your laptop locked when stepping away in a library mainly protects which security goal?",
                "option_a": "Confidentiality",
                "option_b": "Bandwidth speed",
                "option_c": "Screen brightness",
                "option_d": "Hardware warranty",
                "correct_answer": "A",
                "explanation": "Locking your screen stops others nearby from reading private files or messages, protecting Confidentiality.",
            },
            {
                "question": "Why are regular software updates important for beginners?",
                "option_a": "They make every website load without internet",
                "option_b": "They fix known security flaws that attackers target",
                "option_c": "They automatically share your password with friends",
                "option_d": "They remove the need to lock your phone",
                "correct_answer": "B",
                "explanation": "Updates include security patches that close vulnerabilities before automated tools can exploit them.",
            },
        ],
    },
    {
        "title": "Phishing Awareness",
        "topic": "Phishing & Social Engineering",
        "difficulty": "Beginner",
        "duration": "15 min",
        "description": (
            "Learn how attackers craft deceptive emails and messages, and how to "
            "spot lookalike domains and urgency traps safely."
        ),
        "sections": {
            "introduction": (
                "Phishing is a social engineering attack where scammers pretend to be a "
                "trusted organization to trick you into clicking malicious links or sharing logins."
            ),
            "objectives": [
                "Recognize emotional triggers such as artificial urgency and fear.",
                "Inspect sender domains to spot lookalike addresses.",
                "Respond safely to suspicious emails and SMS alerts.",
            ],
            "explanation": (
                "Phishing messages rely on emotion—fear ('account suspended in 2 hours'), "
                "curiosity ('unclaimed campus refund'), or authority ('IT Helpdesk'). "
                "Instead of breaking encryption, attackers try to manipulate human trust."
            ),
            "examples": [
                "Fictional Example: An email claims to be from 'ApexCloud Support' using the address support@apexcloud-verify.example instead of the official domain.",
                "Fictional Example: A text message says 'NovaBank Parcel Fee Due: Pay $2 at novabank-track.example' to harvest card details.",
            ],
            "safety_tips": [
                "Inspect the actual sender domain—not just the display name.",
                "Never log in through urgent links in emails or texts; open the official website directly.",
                "Be suspicious of generic greetings, spelling errors, and sudden deadlines.",
            ],
            "key_points": [
                "Phishing targets human trust rather than software flaws.",
                "Lookalike domains often add extra words like '-verify' or '-login'.",
                "Verify unexpected requests through a separate official channel.",
            ],
        },
        "questions": [
            {
                "question": "Which sender domain is the strongest warning sign of a phishing attempt targeting fictional 'ApexCloud'?",
                "option_a": "support@apexcloud.example",
                "option_b": "security@apexcloud-account-verify.example",
                "option_c": "Both have identical domains",
                "option_d": "Neither can ever be checked",
                "correct_answer": "B",
                "explanation": "Adding extra words like '-account-verify' creates a lookalike domain not owned by the real organization.",
            },
            {
                "question": "Why do phishing emails often warn that your account will be deleted in 2 hours?",
                "option_a": "To improve email delivery speed",
                "option_b": "To create panic so you act before checking carefully",
                "option_c": "Because mail servers delete accounts every afternoon",
                "option_d": "To verify your browser font settings",
                "correct_answer": "B",
                "explanation": "Artificial urgency pushes victims into clicking links quickly without inspecting the sender or URL.",
            },
            {
                "question": "What is the safest response to an unexpected email asking you to reset your bank password?",
                "option_a": "Click the button in the email immediately",
                "option_b": "Reply with your current password for verification",
                "option_c": "Close the email and visit the official app or typed bookmark directly",
                "option_d": "Forward the link to classmates to test it",
                "correct_answer": "C",
                "explanation": "Navigating directly via your own bookmark or official app avoids fake login pages completely.",
            },
        ],
    },
    {
        "title": "Password Safety",
        "topic": "Password & Auth Security",
        "difficulty": "Beginner",
        "duration": "12 min",
        "description": (
            "Discover how long passphrases, unique credentials, and password managers "
            "defend against brute-force and credential stuffing attacks."
        ),
        "sections": {
            "introduction": (
                "Passwords remain the front door to most student portals, emails, and cloud "
                "accounts. Weak or reused passwords are one of the fastest ways accounts are breached."
            ),
            "objectives": [
                "Understand why password reuse leads to credential stuffing attacks.",
                "Create strong, memorable multi-word passphrases.",
                "Explain how password managers improve everyday account security.",
            ],
            "explanation": (
                "Short passwords like 'alex1234' can be guessed in seconds by automated tools. "
                "Even worse, reusing one password across websites enables 'credential stuffing': "
                "if one small forum leaks your password, attackers try it on your email and bank."
            ),
            "examples": [
                "Fictional Example: A student uses 'BlueSky2025' for both a fictional gaming forum and their university email. When the forum suffers a data leak, attackers access the email too.",
                "Fictional Example: Replacing a 7-character password with a 4-word passphrase like 'Cobalt-River-Lantern-92' makes guessing astronomically harder.",
            ],
            "safety_tips": [
                "Use at least 12+ characters—longer passphrases beat short tricky symbols.",
                "Never reuse your email or banking password on any other site.",
                "Use a reputable password manager so every account gets a unique password.",
            ],
            "key_points": [
                "Length and uniqueness matter more than predictable symbol swaps like 'P@ssw0rd'.",
                "Password reuse turns one minor leak into multiple account takeovers.",
                "Password managers make unique strong passwords effortless.",
            ],
        },
        "questions": [
            {
                "question": "Which practice best protects you if a random forum suffers a password breach?",
                "option_a": "Using the exact same strong password everywhere",
                "option_b": "Using a unique password for every separate account",
                "option_c": "Changing only the last digit from 1 to 2",
                "option_d": "Writing one master password in your public bio",
                "correct_answer": "B",
                "explanation": "Unique passwords isolate breaches so a leak on one website cannot unlock your other accounts.",
            },
            {
                "question": "What is 'credential stuffing'?",
                "option_a": "Encrypting a database with random salts",
                "option_b": "Testing leaked email-password pairs automatically on other websites",
                "option_c": "Adding two-factor codes to a login screen",
                "option_d": "Clearing browser cookies after signing out",
                "correct_answer": "B",
                "explanation": "Credential stuffing automates testing leaked passwords from one site against many other services.",
            },
            {
                "question": "Which of the following is the strongest password choice?",
                "option_a": "12345678",
                "option_b": "Password@1",
                "option_c": "Cedar-Orbit-Velvet-47",
                "option_d": "alex2004",
                "correct_answer": "C",
                "explanation": "Long, random multi-word passphrases drastically increase the time required for brute-force guessing.",
            },
        ],
    },
    {
        "title": "Social Media Privacy",
        "topic": "Social Media Privacy",
        "difficulty": "Beginner",
        "duration": "12 min",
        "description": (
            "Control what personal details you expose online so strangers cannot use "
            "overshared clues for impersonation or password guessing."
        ),
        "sections": {
            "introduction": (
                "Social platforms make sharing effortless, but public details like birthdates, "
                "pet names, and daily routines can help scammers target you convincingly."
            ),
            "objectives": [
                "Identify personal details that should never be posted publicly.",
                "Audit privacy controls and connected third-party apps.",
                "Prevent oversharing from weakening account recovery questions.",
            ],
            "explanation": (
                "Attackers use Open-Source Intelligence (OSINT)—gathering public posts, tagged photos, "
                "and profile bios—to answer security questions or craft realistic pretext messages."
            ),
            "examples": [
                "Fictional Example: Posting a photo of a new student ID badge reveals your college ID number and birth month, helping an impersonator contact fictional campus support.",
                "Fictional Example: Answering viral 'First pet + street you grew up on' quizzes publicly gives away common account recovery answers.",
            ],
            "safety_tips": [
                "Set profiles to private/friends-only and audit third-party app permissions regularly.",
                "Avoid posting photos of ID cards, boarding passes, keys, or home addresses.",
                "Use random answers in a password manager for security questions instead of real facts.",
            ],
            "key_points": [
                "Public posts can be collected by strangers and automated scrapers.",
                "Never share documents, IDs, or recovery-question facts publicly.",
                "Review privacy settings whenever a platform updates its defaults.",
            ],
        },
        "questions": [
            {
                "question": "Why is sharing viral 'What was your first pet's name?' posts risky?",
                "option_a": "It slows down your Wi-Fi router",
                "option_b": "It can reveal answers used for account recovery security questions",
                "option_c": "It deletes your browser bookmarks",
                "option_d": "It disables HTTPS encryption",
                "correct_answer": "B",
                "explanation": "Many websites ask personal trivia for recovery; posting those facts publicly helps attackers guess them.",
            },
            {
                "question": "What should you do with old third-party quizzes or apps connected to your social account?",
                "option_a": "Leave all of them connected forever",
                "option_b": "Review and revoke access for apps you no longer use",
                "option_c": "Share your social password inside the app",
                "option_d": "Make your profile completely public",
                "correct_answer": "B",
                "explanation": "Revoking unused app permissions minimizes how much profile data third-party services can read.",
            },
            {
                "question": "Which photo is unsafe to post publicly on social media?",
                "option_a": "A sunset over a park",
                "option_b": "A close-up of your college ID card or ticket barcode",
                "option_c": "A picture of your favorite notebook cover",
                "option_d": "A digital art wallpaper",
                "correct_answer": "B",
                "explanation": "ID cards and barcodes contain personal identifiers that scammers can misuse for impersonation.",
            },
        ],
    },
    {
        "title": "Safe Internet Browsing",
        "topic": "Network & Web Browsing",
        "difficulty": "Beginner",
        "duration": "15 min",
        "description": (
            "Understand HTTPS encryption, public Wi-Fi risks, fake download buttons, "
            "and safe browser extensions."
        ),
        "sections": {
            "introduction": (
                "Your web browser is your daily gateway to coursework, banking, and cloud apps—making "
                "safe browsing habits essential for protecting sensitive sessions."
            ),
            "objectives": [
                "Explain what HTTPS protects and what it does not verify.",
                "Protect sensitive logins when using public or campus Wi-Fi.",
                "Spot deceptive download ads and fake browser update pop-ups.",
            ],
            "explanation": (
                "HTTPS encrypts data traveling between your browser and a website so others on the "
                "same Wi-Fi cannot read your passwords. However, HTTPS only encrypts the connection—it "
                "does NOT prove a lookalike phishing domain is trustworthy."
            ),
            "examples": [
                "Fictional Example: On open 'Campus_Cafe_Free' Wi-Fi, logging into a plain HTTP page exposes form inputs to anyone sniffing traffic on that network.",
                "Fictional Example: A download page shows three flashy green 'Download Now' ads above the real link, tricking visitors into installing adware.",
            ],
            "safety_tips": [
                "Confirm both HTTPS and the exact domain spelling before entering credentials.",
                "Avoid sensitive logins on unknown open public Wi-Fi; prefer mobile data or a trusted VPN.",
                "Install browser extensions only from official stores and keep permissions minimal.",
            ],
            "key_points": [
                "HTTPS encrypts traffic in transit, preventing eavesdropping on shared networks.",
                "Always check the domain name too—fake sites can also use HTTPS certificates.",
                "Watch out for deceptive pop-up update warnings and lookalike download ads.",
            ],
        },
        "questions": [
            {
                "question": "Does seeing the HTTPS padlock guarantee a website is legitimate and safe?",
                "option_a": "Yes, scammers can never get HTTPS certificates",
                "option_b": "No—HTTPS encrypts the connection, so you must still verify the domain name",
                "option_c": "Yes, it means the site has no malware",
                "option_d": "HTTPS only works on desktop computers",
                "correct_answer": "B",
                "explanation": "Attackers can register lookalike domains with valid HTTPS certificates; always check the domain spelling too.",
            },
            {
                "question": "What is the main danger of entering passwords on a plain HTTP site over public cafe Wi-Fi?",
                "option_a": "Your screen resolution drops",
                "option_b": "Traffic is unencrypted and can be intercepted on the local network",
                "option_c": "Your battery drains twice as fast",
                "option_d": "The browser deletes your downloads",
                "correct_answer": "B",
                "explanation": "Without HTTPS encryption, passwords and session cookies sent over open Wi-Fi can be captured.",
            },
            {
                "question": "If a random website pop-up says 'Your browser is outdated—install PatchSetup.exe now', what should you do?",
                "option_a": "Download and run the file quickly",
                "option_b": "Close the tab and check updates only inside your browser's official settings",
                "option_c": "Disable your antivirus software first",
                "option_d": "Send the file to classmates",
                "correct_answer": "B",
                "explanation": "Fake update pop-ups are a classic malware delivery trick; real updates happen via official settings.",
            },
        ],
    },
    {
        "title": "Online Fraud Awareness",
        "topic": "Digital Fraud Prevention",
        "difficulty": "Beginner",
        "duration": "14 min",
        "description": (
            "Recognize common student-targeted online scams including fake scholarships, "
            "QR code traps, and urgent payment frauds."
        ),
        "sections": {
            "introduction": (
                "Online fraudsters frequently target college students with fake internships, "
                "scholarship fee scams, tech-support calls, and counterfeit shopping deals."
            ),
            "objectives": [
                "Spot advance-fee internship, scholarship, and marketplace scams.",
                "Understand why PINs and OTPs are never required to receive money.",
                "Verify suspicious payment requests before sending funds.",
            ],
            "explanation": (
                "Most digital scams ask you to pay upfront via untraceable methods (gift cards, "
                "crypto transfers, or instant peer-to-peer payments) or pressure you to keep the "
                "transaction secret from family or campus advisors."
            ),
            "examples": [
                "Fictional Example: A message offers a guaranteed 'NovaTech Remote Internship' but demands a $45 'onboarding kit fee' via gift card before an interview.",
                "Fictional Example: A fake buyer on a student marketplace sends a QR code claiming you must scan it and enter your PIN to 'receive' payment.",
            ],
            "safety_tips": [
                "Legitimate employers and scholarships never ask for gift cards or upfront fees.",
                "Never enter a PIN or OTP to receive money—authentication codes only authorize outgoing actions.",
                "Verify too-good-to-be-true deals and check seller reviews independently.",
            ],
            "key_points": [
                "Upfront fees or gift-card payment requests are major fraud red flags.",
                "You never need to enter a PIN or OTP just to receive funds.",
                "Pause and verify independently whenever money or urgency is involved.",
            ],
        },
        "questions": [
            {
                "question": "A fictional internship recruiter asks you to buy a gift card for 'equipment verification' before starting. What is this?",
                "option_a": "Standard university hiring policy",
                "option_b": "A classic advance-fee employment scam",
                "option_c": "Two-factor authentication",
                "option_d": "Encrypted payroll setup",
                "correct_answer": "B",
                "explanation": "Legitimate employers never ask candidates to pay upfront fees or send gift cards.",
            },
            {
                "question": "When selling an item online, someone asks you to enter your bank PIN to 'accept' their payment. What should you know?",
                "option_a": "PINs and OTPs authorize outgoing payments/access, never incoming money",
                "option_b": "You must share your PIN to unlock deposits",
                "option_c": "Only share half of your PIN",
                "option_d": "Screenshots of PINs are safe to send",
                "correct_answer": "A",
                "explanation": "Receiving money never requires entering your PIN or sharing a one-time passcode.",
            },
            {
                "question": "Why do fraudsters prefer payment by gift cards or irreversible transfers?",
                "option_a": "They earn student discounts",
                "option_b": "They are hard to trace and almost impossible to reverse",
                "option_c": "They automatically verify your college ID",
                "option_d": "They protect the buyer with escrow",
                "correct_answer": "B",
                "explanation": "Scammers push victims toward irreversible payment methods so funds cannot be recovered.",
            },
        ],
    },
    {
        "title": "Two-Factor Authentication",
        "topic": "Multi-Factor Authentication",
        "difficulty": "Beginner",
        "duration": "10 min",
        "description": (
            "Learn how Two-Factor Authentication (2FA) stops attackers even if your password "
            "is leaked, and how to defeat MFA fatigue attacks."
        ),
        "sections": {
            "introduction": (
                "Two-Factor Authentication (2FA) adds a second verification step beyond your "
                "password—turning a stolen password into a dead end for attackers."
            ),
            "objectives": [
                "Compare the three authentication factors (know, have, are).",
                "Choose stronger 2FA methods like authenticator apps over SMS.",
                "Defend against unexpected MFA approval fatigue prompts.",
            ],
            "explanation": (
                "Authentication factors fall into three categories: something you know (password), "
                "something you have (authenticator app or hardware key), and something you are "
                "(fingerprint or face scan). Authenticator apps and security keys are much stronger "
                "than SMS texts, which can be targeted by SIM-swapping."
            ),
            "examples": [
                "Fictional Example: An attacker buys a leaked password for 'student@college.example', but gets blocked at login because an authenticator app code is required.",
                "Fictional Example: Your phone receives 5 unexpected login approval prompts at midnight (MFA Fatigue). Denying them and changing your password stops the intruder.",
            ],
            "safety_tips": [
                "Enable 2FA on your email, banking, GitHub, and cloud storage accounts first.",
                "Prefer authenticator apps or hardware passkeys over SMS codes when available.",
                "Never approve an unexpected 2FA prompt or share a 6-digit code with anyone.",
            ],
            "key_points": [
                "2FA combines two different proof factors (such as password + device).",
                "Never share one-time passcodes—even with someone claiming to be support.",
                "Store backup recovery codes safely offline in case you lose your phone.",
            ],
        },
        "questions": [
            {
                "question": "Which combination represents true Two-Factor Authentication (2FA)?",
                "option_a": "Two different passwords typed back-to-back",
                "option_b": "A password (something you know) plus an authenticator app code (something you have)",
                "option_c": "Your username and your email address",
                "option_d": "Saving your password in two browsers",
                "correct_answer": "B",
                "explanation": "True 2FA requires two distinct factor types—like knowledge (password) and possession (authenticator device).",
            },
            {
                "question": "What should you do if your phone suddenly shows repeated 2FA login prompts you did not trigger?",
                "option_a": "Tap Approve so the notifications stop",
                "option_b": "Deny the prompts immediately and change your password",
                "option_c": "Turn off 2FA permanently",
                "option_d": "Post the code online for help",
                "correct_answer": "B",
                "explanation": "Unexpected 2FA prompts indicate someone likely knows your password; deny them and reset your password.",
            },
            {
                "question": "Why are authenticator apps generally safer than SMS text codes?",
                "option_a": "SMS codes can be exposed via SIM-swapping or phone-number hijacking",
                "option_b": "Authenticator apps remove the need for passwords forever",
                "option_c": "SMS messages cost $50 per login",
                "option_d": "Authenticator apps work only on public Wi-Fi",
                "correct_answer": "A",
                "explanation": "Authenticator apps generate codes locally on your device, avoiding carrier SIM-swap risks.",
            },
        ],
    },
    {
        "title": "Personal Data Protection",
        "topic": "Data Privacy & Protection",
        "difficulty": "Intermediate",
        "duration": "20 min",
        "description": (
            "Protect sensitive files, apply least privilege, maintain offline/cloud backups, "
            "and handle personal data responsibly in apps and devices."
        ),
        "sections": {
            "introduction": (
                "Personal data protection covers how you store, share, encrypt, and back up "
                "sensitive documents—and how developers protect user data in software."
            ),
            "objectives": [
                "Apply the Principle of Least Privilege to accounts and apps.",
                "Follow the 3-2-1 backup strategy to protect coursework and files.",
                "Understand why secrets and user data must be protected in software.",
            ],
            "explanation": (
                "Follow the Principle of Least Privilege: give apps, teammates, and accounts only "
                "the minimum access needed. Combine device encryption with the 3-2-1 backup rule "
                "(3 copies of important files, on 2 different media, with 1 offsite/cloud copy) "
                "so ransomware or hardware failure never wipes out your college work."
            ),
            "examples": [
                "Fictional Example: A student's laptop drive fails before project submission, but their encrypted cloud backup restores all code in minutes.",
                "Fictional Example: When building a student web app, hashing passwords with Werkzeug and keeping database credentials in `.env` (never GitHub) protects every user.",
            ],
            "safety_tips": [
                "Turn on full-disk encryption (BitLocker / FileVault) and device screen locks.",
                "Follow the 3-2-1 backup habit for thesis files, photos, and code repositories.",
                "Never upload `.env` files, API tokens, or personal identity scans to public repos.",
            ],
            "key_points": [
                "Least Privilege limits the damage if any single account or app is compromised.",
                "Encrypted backups protect against both theft and ransomware data loss.",
                "Protecting credentials and user data is a core developer responsibility.",
            ],
        },
        "questions": [
            {
                "question": "What does the Principle of Least Privilege mean?",
                "option_a": "Giving every user full administrator rights",
                "option_b": "Granting only the minimum permissions needed to complete a task",
                "option_c": "Deleting all user accounts every week",
                "option_d": "Sharing one admin login across a team",
                "correct_answer": "B",
                "explanation": "Least Privilege minimizes risk by ensuring accounts and apps cannot access data they do not need.",
            },
            {
                "question": "In the 3-2-1 backup rule, what does the '1' stand for?",
                "option_a": "1 backup stored offsite or in the cloud away from your main device",
                "option_b": "1 password reused across all cloud drives",
                "option_c": "1 backup saved inside the exact same folder",
                "option_d": "1 backup deleted every month",
                "correct_answer": "A",
                "explanation": "Keeping at least 1 offsite/cloud copy protects your data from local theft, fire, or drive failure.",
            },
            {
                "question": "Why must `.env` files containing `DATABASE_URL` and secret keys stay in `.gitignore`?",
                "option_a": "GitHub rejects any project with environment variables",
                "option_b": "Committing `.env` exposes live credentials publicly in repository history",
                "option_c": "Python cannot read `.env` files if they are tracked by Git",
                "option_d": "`.gitignore` encrypts PostgreSQL databases automatically",
                "correct_answer": "B",
                "explanation": "Anyone viewing a public GitHub repo (or its commit history) can steal exposed keys and database credentials.",
            },
        ],
    },
]


# Fictional educational sample messages for the Phishing Detective Challenge
PHISHING_CHALLENGE_CASES = [
    {
        "id": 1,
        "channel": "Email",
        "sender_name": "ApexCloud Security Desk",
        "sender_address": "alerts@apexcloud-account-verify.example",
        "subject": "URGENT: Your Student Cloud Account Closes in 2 Hours",
        "body": (
            "Dear User, unusual sign-in activity was flagged on your ApexCloud drive. "
            "Confirm your password within 2 hours or all project files will be permanently deleted."
        ),
        "link_preview": "https://apexcloud-account-verify.example/reset-now",
        "is_suspicious": True,
        "warning_signs": [
            "Lookalike domain (apexcloud-account-verify.example) instead of an official domain.",
            "Artificial 2-hour deadline meant to trigger panic.",
            "Generic greeting ('Dear User') and threat of immediate data deletion.",
        ],
        "explanation": (
            "This is a classic phishing email. Attackers combine urgency ('2 hours') with a "
            "lookalike domain to trick students into entering credentials on a fake site."
        ),
    },
    {
        "id": 2,
        "channel": "Email",
        "sender_name": "Nova Institute Library",
        "sender_address": "notices@library.novacollege.example",
        "subject": "Reminder: Book Return Due in 3 Days",
        "body": (
            "Hello Alex, your borrowed book 'Introduction to Network Defense' is due back "
            "this Friday. No action is needed if you plan to return it in person, or renew "
            "inside the official campus library portal."
        ),
        "link_preview": "No login link embedded — directs you to use the official campus portal.",
        "is_suspicious": False,
        "warning_signs": [
            "Consistent sender domain (library.novacollege.example).",
            "No urgent threat, no password prompt, and no suspicious external login URL.",
        ],
        "explanation": (
            "This is a legitimate informational notice. It uses the institution's normal domain, "
            "does not pressure you for credentials, and encourages accessing the official portal directly."
        ),
    },
    {
        "id": 3,
        "channel": "SMS Alert",
        "sender_name": "ParcelExpress",
        "sender_address": "+1-555-0194 (Unverified SMS)",
        "subject": "Delivery Paused — $1.95 Customs Fee Required",
        "body": (
            "ParcelExpress: Your campus package cannot be delivered due to an unpaid $1.95 "
            "handling fee. Pay immediately via card at the link below to avoid return."
        ),
        "link_preview": "http://parcelexpress-fee-pay.example/card",
        "is_suspicious": True,
        "warning_signs": [
            "Unencrypted HTTP link (http://) on a lookalike domain (parcelexpress-fee-pay.example).",
            "Requests card details for a tiny unexpected fee.",
            "Unexpected SMS demanding immediate payment.",
        ],
        "explanation": (
            "This is smishing (SMS phishing). Scammers use small delivery fees and unverified "
            "links to steal payment card details."
        ),
    },
    {
        "id": 4,
        "channel": "Email",
        "sender_name": "NovaBank Rewards Team",
        "sender_address": "gift@novabank-promo-winner.example",
        "subject": "Confirm Your PIN to Claim $250 Student Grant",
        "body": (
            "Congratulations! You were randomly selected for a $250 NovaBank Campus Grant. "
            "Reply with your mobile banking PIN and one-time passcode so we can deposit the reward."
        ),
        "link_preview": "Requests reply with banking PIN & OTP",
        "is_suspicious": True,
        "warning_signs": [
            "Asks for your PIN and one-time passcode (OTP) to 'receive' money.",
            "Lookalike promotional domain (novabank-promo-winner.example).",
            "Too-good-to-be-true unexpected cash prize.",
        ],
        "explanation": (
            "This is a phishing/fraud attempt. Legitimate banks NEVER ask for your PIN or OTP, "
            "and you never need to enter a PIN to receive funds."
        ),
    },
    {
        "id": 5,
        "channel": "Email",
        "sender_name": "CyberLearn Security Club",
        "sender_address": "events@cyberclub.novacollege.example",
        "subject": "Friday Workshop Schedule: Intro to Password Managers",
        "body": (
            "Hi everyone, our beginner workshop meets this Friday at 4:00 PM in Lab Room 204. "
            "Bring a notebook if you'd like to follow along—no sign-in or downloads are required beforehand."
        ),
        "link_preview": "No links or attachments included.",
        "is_suspicious": False,
        "warning_signs": [
            "Clear campus club domain (cyberclub.novacollege.example).",
            "Contains only event details—no links, attachments, or credential requests.",
        ],
        "explanation": (
            "This is a legitimate announcement. It comes from the expected campus domain and "
            "makes no suspicious requests for passwords, downloads, or payments."
        ),
    },
]


def seed_courses_quizzes_and_awareness() -> None:
    """Idempotently seed default Courses, Quizzes, AwarenessActivities, and PlatformSetting."""
    topic_to_course: dict[str, Course] = {}
    slug_to_course: dict[str, Course] = {}
    for c_item in COURSES_SEED_DATA:
        course = Course.query.filter_by(slug=c_item["slug"]).first()
        if course is None:
            course = Course(
                title=c_item["title"],
                slug=c_item["slug"],
                category=c_item["category"],
                level=c_item["level"],
                description=c_item["description"],
                thumbnail_url=c_item["thumbnail_url"],
                is_published=True,
                sort_order=c_item["sort_order"],
            )
            db.session.add(course)
            db.session.flush()
        slug_to_course[c_item["slug"]] = course
        for t in c_item["topics"]:
            topic_to_course[t] = course

    for lesson in Lesson.query.order_by(Lesson.id.asc()).all():
        if lesson.course_id is None and lesson.topic in topic_to_course:
            lesson.course_id = topic_to_course[lesson.topic].id

        if lesson.questions:
            quiz = Quiz.query.filter_by(lesson_id=lesson.id).first()
            if quiz is None:
                quiz = Quiz(
                    title=f"{lesson.title} Quiz",
                    topic=lesson.topic,
                    course_id=lesson.course_id,
                    lesson_id=lesson.id,
                    instructions=lesson.quiz_instructions or "Answer all questions carefully.",
                    is_published=lesson.is_published,
                )
                db.session.add(quiz)
                db.session.flush()
            elif quiz.course_id is None and lesson.course_id is not None:
                quiz.course_id = lesson.course_id
            for q in lesson.questions:
                if q.quiz_id is None:
                    q.quiz_id = quiz.id

    for sm_item in STUDY_MATERIALS_SEED_DATA:
        if StudyMaterial.query.filter_by(title=sm_item["title"]).first() is None:
            parent_course = slug_to_course.get(sm_item["course_slug"])
            db.session.add(
                StudyMaterial(
                    title=sm_item["title"],
                    material_type=sm_item["material_type"],
                    description=sm_item["description"],
                    content_text=sm_item["content_text"],
                    course_id=parent_course.id if parent_course else None,
                    is_published=True,
                )
            )

    for b_item in BEGINNER_STUDY_MATERIALS_DATA:
        exists = BeginnerStudyMaterial.query.filter(
            (BeginnerStudyMaterial.slug == b_item["slug"])
            | (BeginnerStudyMaterial.title == b_item["title"])
        ).first()
        if exists is None:
            db.session.add(
                BeginnerStudyMaterial(
                    module_number=b_item["module_number"],
                    module_title=b_item["module_title"],
                    topic_order=b_item["topic_order"],
                    slug=b_item["slug"],
                    title=b_item["title"],
                    summary=b_item["summary"],
                    difficulty=b_item.get("difficulty", "Beginner"),
                    estimated_minutes=b_item.get("estimated_minutes", 6),
                    content_body=b_item["content_body"],
                    key_concepts_json=json.dumps(b_item.get("key_concepts", [])),
                    real_world_example=b_item.get("real_world_example", ""),
                    safety_tip=b_item.get("safety_tip", ""),
                    is_published=True,
                )
            )

    if AwarenessActivity.query.count() == 0:
        for case in PHISHING_CHALLENGE_CASES:
            db.session.add(
                AwarenessActivity(
                    title=case["subject"],
                    activity_type="phishing_example" if case["is_suspicious"] else "safety_scenario",
                    channel=case["channel"],
                    sender_label=f"{case['sender_name']} <{case['sender_address']}>",
                    subject_line=case["subject"],
                    message_body=f"{case['body']}\n\nLink Preview: {case['link_preview']}",
                    expected_verdict="suspicious" if case["is_suspicious"] else "legitimate",
                    warning_signs_json=json.dumps(case["warning_signs"]),
                    explanation=case["explanation"],
                    is_published=True,
                )
            )

    if PlatformSetting.query.first() is None:
        db.session.add(PlatformSetting())


def seed_lessons_and_questions() -> tuple[int, int]:
    """
    Insert the 8 lessons, default courses, quizzes, awareness cases & settings without duplicates.
    Returns (lessons_created, questions_created).
    """
    lessons_created = 0
    questions_created = 0

    for item in LESSONS_DATA:
        lesson = Lesson.query.filter_by(title=item["title"]).first()
        serialized_content = json.dumps(item["sections"])
        est_minutes = int(str(item.get("duration", "15")).split()[0])

        if lesson is None:
            lesson = Lesson(
                title=item["title"],
                topic=item["topic"],
                description=item["description"],
                lesson_content=serialized_content,
                difficulty=item["difficulty"],
                estimated_minutes=est_minutes,
            )
            db.session.add(lesson)
            db.session.flush()  # Obtain lesson.id before inserting QuizQuestions
            lessons_created += 1
        else:
            lesson.topic = item["topic"]
            lesson.description = item["description"]
            lesson.lesson_content = serialized_content
            lesson.difficulty = item["difficulty"]
            lesson.estimated_minutes = est_minutes

        for q in item["questions"]:
            exists = QuizQuestion.query.filter_by(
                topic=item["topic"],
                question=q["question"],
            ).first()

            if exists is None:
                db.session.add(
                    QuizQuestion(
                        lesson_id=lesson.id,
                        topic=item["topic"],
                        question=q["question"],
                        option_a=q["option_a"],
                        option_b=q["option_b"],
                        option_c=q["option_c"],
                        option_d=q["option_d"],
                        correct_answer=q["correct_answer"],
                        explanation=q["explanation"],
                    )
                )
                questions_created += 1

    seed_courses_quizzes_and_awareness()
    db.session.commit()
    return lessons_created, questions_created


def main() -> None:
    """Connect to PostgreSQL and run the idempotent seed operation."""
    from app import app

    if not app.config.get("DATABASE_CONFIGURED"):
        print("[ERROR] DATABASE_URL is not configured in your .env file.")
        print("Set your Neon PostgreSQL DATABASE_URL in .env and run `python init_db.py` first.")
        raise SystemExit(1)

    with app.app_context():
        try:
            from cyber_domain.service import seed_cybersecurity_domain

            lessons_added, questions_added = seed_lessons_and_questions()
            total_lessons = Lesson.query.count()
            total_questions = QuizQuestion.query.count()
            c_mods, c_less, c_qs = seed_cybersecurity_domain()
            print(
                f"[OK] Seed complete: +{lessons_added} hub lessons ({total_lessons} total), "
                f"+{questions_added} hub quiz questions ({total_questions} total)."
            )
            print(
                f"[OK] Cybersecurity Domain seeded: +{c_mods} modules, "
                f"+{c_less} lessons, +{c_qs} questions."
            )
        except SQLAlchemyError as exc:
            db.session.rollback()
            print("[ERROR] Failed to seed PostgreSQL database.")
            print(f"Error type: {exc.__class__.__name__}")
            print("Make sure you ran `python init_db.py` first so all tables exist.")
            raise SystemExit(1)


if __name__ == "__main__":
    main()
