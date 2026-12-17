"""
Practice Zone Safe Activities, Learning Paths Metadata, and Achievement Badges
-----------------------------------------------------------------------------
All activities run strictly inside CyberLearn's isolated educational sandbox
using safe `.example` domains and zero real scanning or password storage.
"""

from __future__ import annotations


LEARNING_PATHS = [
    {
        "slug": "beginner",
        "title": "Cybersecurity Beginner Path",
        "level": "Beginner",
        "modules": [1, 2, 3, 4],
        "badge_slug": "path-beginner",
        "badge_title": "Beginner Path Graduate",
        "description": "Start from zero: learn core cybersecurity ideas, networks, strong passwords, MFA, and spotting phishing scams.",
        "outcome": "Build confident everyday digital defense habits across laptops, phones, and college portals.",
    },
    {
        "slug": "intermediate",
        "title": "Cybersecurity Intermediate Path",
        "level": "Intermediate",
        "modules": [5, 6, 7, 8, 9],
        "badge_slug": "path-intermediate",
        "badge_title": "Intermediate Path Specialist",
        "description": "Dive deeper into malware defense, web application security, legal ethical hacking, cryptography, and OS hardening.",
        "outcome": "Understand how modern apps stay secure, how encryption protects data, and how defenders think.",
    },
    {
        "slug": "advanced",
        "title": "Cybersecurity Advanced Awareness Path",
        "level": "Intermediate – Advanced",
        "modules": [10],
        "badge_slug": "path-advanced",
        "badge_title": "Advanced Awareness Scholar",
        "description": "Explore cybersecurity careers, SOC monitoring, digital forensics, cloud shared responsibility, IR, and certifications.",
        "outcome": "Chart a clear roadmap toward entry-level certifications and security portfolios.",
    },
]


BADGE_CATALOG = [
    {"slug": "cybersecurity-explorer", "title": "Cybersecurity Explorer", "description": "Complete all lessons in Module 1: Introduction to Cybersecurity.", "icon": "shield", "xp_reward": 50},
    {"slug": "network-learner", "title": "Network Learner", "description": "Complete all lessons in Module 2: Computer and Network Fundamentals.", "icon": "globe", "xp_reward": 50},
    {"slug": "password-guardian", "title": "Password Guardian", "description": "Complete all lessons in Module 3: Password and Account Security.", "icon": "lock", "xp_reward": 50},
    {"slug": "phishing-detective", "title": "Phishing Detective", "description": "Complete Module 4 or score 80%+ in the Phishing Detective activity.", "icon": "mail", "xp_reward": 60},
    {"slug": "malware-defender", "title": "Malware Defender", "description": "Complete all lessons in Module 5: Malware and Threat Awareness.", "icon": "alert", "xp_reward": 60},
    {"slug": "appsec-apprentice", "title": "AppSec Apprentice", "description": "Complete all lessons in Module 6: Web Application Security Basics.", "icon": "code", "xp_reward": 70},
    {"slug": "ethical-guardian", "title": "Ethical Guardian", "description": "Complete all lessons in Module 7: Ethical Hacking Fundamentals.", "icon": "award", "xp_reward": 70},
    {"slug": "crypto-beginner", "title": "Crypto Beginner", "description": "Complete all lessons in Module 8: Cryptography Basics.", "icon": "key", "xp_reward": 70},
    {"slug": "device-sentinel", "title": "Device Sentinel", "description": "Complete all lessons in Module 9: Operating System and Device Security.", "icon": "cpu", "xp_reward": 70},
    {"slug": "quiz-master", "title": "Quiz Master", "description": "Pass at least 5 quizzes or module assessments with 70% or higher.", "icon": "star", "xp_reward": 80},
    {"slug": "path-pathfinder", "title": "Learning Path Graduate", "description": "Finish any complete Cybersecurity Learning Path.", "icon": "flag", "xp_reward": 100},
    {"slug": "cybersecurity-champion", "title": "Cybersecurity Champion", "description": "Reach 500+ XP across Cybersecurity modules, quizzes, and safe labs.", "icon": "trophy", "xp_reward": 150},
]


PRACTICE_PHISHING_CASES = [
    {
        "id": 1,
        "channel": "Email",
        "sender": "Campus IT Security <it-urgent@campus-portal-verify.example>",
        "subject": "FINAL WARNING: Account closes in 45 minutes",
        "body": "We detected unusual sync. Click http://campus-portal-verify.example/reset and confirm your password and 2FA code right now.",
        "is_phishing": True,
        "clues": ["Lookalike external domain `.example`", "45-minute panic deadline", "Asks for password + 2FA code"],
    },
    {
        "id": 2,
        "channel": "Email",
        "sender": "University Library <notices@library.university.edu>",
        "subject": "Reminder: Book due back Friday",
        "body": "Hello Student, please return 'Computer Networks Intro' to the library desk by Friday at 5:00 PM. Sign in via your saved library bookmark to renew online.",
        "is_phishing": False,
        "clues": ["No urgent threat", "Asks you to use your saved official portal bookmark", "Requests zero passwords or payments"],
    },
    {
        "id": 3,
        "channel": "SMS (Smishing)",
        "sender": "+1-555-0194",
        "subject": "FastParcel Delivery Fee Pending",
        "body": "Your campus parcel could not deliver. Pay $1.25 re-route fee within 2 hrs at http://fastparcel-pay-link.example/tx9",
        "is_phishing": True,
        "clues": ["Unexpected tiny payment link via SMS", "Short urgent deadline", "Suspicious unofficial domain"],
    },
    {
        "id": 4,
        "channel": "Direct Message",
        "sender": "Club Treasurer (New Account)",
        "subject": "Urgent favor between meetings!!",
        "body": "Hey, I'm stuck without my wallet. Can you send me 2 digital gift card PINs right now? I'll pay you back tomorrow!",
        "is_phishing": True,
        "clues": ["Gift card payment demand", "Urgency & no voice/in-person verification", "Impersonation pretext"],
    },
    {
        "id": 5,
        "channel": "App Notice",
        "sender": "GitHub Classroom <noreply@classroom.github.com>",
        "subject": "Assignment link posted inside portal",
        "body": "Your instructor published Lab 4 inside Classroom. Open your existing Classroom dashboard directly to view instructions.",
        "is_phishing": False,
        "clues": ["Directs to normal official dashboard", "Requests no secrets or external payments"],
    },
    {
        "id": 6,
        "channel": "Email Attachment",
        "sender": "Finance Desk <billing@vendor-invoices.example>",
        "subject": "Overdue Tuition Invoice #8821",
        "body": "Open attached `Invoice_8821_LoginForm.html` offline and type your student password to view fee breakdown.",
        "is_phishing": True,
        "clues": ["Offline `.html` login form attachment", "External strange sender domain", "Asks for portal password inside attachment"],
    },
]


SECURE_OR_INSECURE_ITEMS = [
    {"id": 1, "habit": "Signing into online banking over unencrypted open cafe Wi-Fi on an `http://` page.", "secure": False, "reason": "Unencrypted HTTP on open Wi-Fi exposes data in transit; switch to cellular data/VPN and verify HTTPS."},
    {"id": 2, "habit": "Using a unique 16-character passphrase generated by a password manager for every site.", "secure": True, "reason": "Unique long passwords eliminate credential-stuffing risk across sites."},
    {"id": 3, "habit": "Plugging an unlabeled USB stick found on a library bench into your personal laptop.", "secure": False, "reason": "Dropped USB drives are a classic physical baiting hazard—hand them to campus security instead."},
    {"id": 4, "habit": "Enabling an Authenticator App (TOTP) 2FA and saving offline recovery codes.", "secure": True, "reason": "App-based 2FA strongly blocks stolen passwords and avoids SMS SIM-swapping risks."},
    {"id": 5, "habit": "Approving an unexpected 2FA login alert at 2:00 AM just to silence phone buzzes.", "secure": False, "reason": "That is MFA Fatigue—always deny unexpected prompts and change your password immediately."},
    {"id": 6, "habit": "Pressing Win+L / Ctrl+Cmd+Q to lock your laptop screen before walking to get coffee.", "secure": True, "reason": "Quick screen locking stops physical tampering and snooping in public rooms."},
    {"id": 7, "habit": "Clicking 'Save Password' and leaving email open on a shared library computer.", "secure": False, "reason": "Use private/guest windows on shared PCs and always click Logout explicitly."},
    {"id": 8, "habit": "Keeping automatic OS updates enabled and storing one offline backup copy.", "secure": True, "reason": "Regular updates close known bugs while offline backups neutralize ransomware."},
]


PRACTICE_SCENARIO_CHALLENGES = [
    {
        "id": 1,
        "title": "Sudden Midnight MFA Alerts",
        "prompt": "While studying at midnight, your phone receives 3 consecutive 2FA approval notifications for your email—yet you are not logging in.",
        "choices": [
            {"key": "A", "label": "Tap 'Approve' once so the alerts stop."},
            {"key": "B", "label": "Deny every request, immediately change your email password to a new unique passphrase, and audit active sessions."},
            {"key": "C", "label": "Turn off 2FA permanently."},
        ],
        "correct": "B",
        "explanation": "Repeated unexpected 2FA alerts mean someone likely guessed or reused your password. Deny, rotate the password, and revoke active sessions.",
    },
    {
        "id": 2,
        "title": "Coffee Shop Urgent Tuition Portal",
        "prompt": "At an airport cafe, Wi-Fi `Airport_Guest_Free` prompts a browser warning saying the portal certificate cannot be verified.",
        "choices": [
            {"key": "A", "label": "Click 'Proceed anyway' and type your bank login quickly."},
            {"key": "B", "label": "Disconnect from the Wi-Fi, switch to mobile cellular data or a trusted VPN, and verify clean HTTPS before signing in."},
            {"key": "C", "label": "Lower your screen lock timer to Never."},
        ],
        "correct": "B",
        "explanation": "Never bypass certificate warnings on public Wi-Fi; switch to a trusted encrypted channel.",
    },
    {
        "id": 3,
        "title": "Accidental Phishing Click",
        "prompt": "A friend realizes 90 seconds ago they clicked a fake scholarship email link and entered their college password.",
        "choices": [
            {"key": "A", "label": "Keep quiet so nobody notices."},
            {"key": "B", "label": "Immediately change the college password (and any site sharing it), revoke active sessions, enable/check 2FA, and report to Campus IT."},
            {"key": "C", "label": "Forward the phishing email to the class chat."},
        ],
        "correct": "B",
        "explanation": "Rapid credential rotation, session revocation, and IT reporting stop attackers before misuse happens.",
    },
    {
        "id": 4,
        "title": "Shared Drive Misconfiguration",
        "prompt": "You see your club's private budget spreadsheet has 'Anyone with the link can EDIT' enabled by accident.",
        "choices": [
            {"key": "A", "label": "Switch link sharing immediately to 'Restricted' for club officers only, applying Least Privilege."},
            {"key": "B", "label": "Leave it public because nobody knows the link."},
            {"key": "C", "label": "Store club bank PINs inside cell A1."},
        ],
        "correct": "A",
        "explanation": "Applying Least Privilege protects data integrity and confidentiality.",
    },
    {
        "id": 5,
        "title": "Pop-Up Browser Security Fix",
        "prompt": "A blog banner flashes red claiming 'Your Browser Is Outdated—Download Fix_Installer.exe Immediately!'",
        "choices": [
            {"key": "A", "label": "Download and run Fix_Installer.exe as Administrator."},
            {"key": "B", "label": "Close the tab without clicking, and check updates strictly inside your browser's official Settings -> About menu."},
            {"key": "C", "label": "Turn off antivirus so it installs faster."},
        ],
        "correct": "B",
        "explanation": "Fake update banners deliver malware; genuine browsers update exclusively through official built-in settings.",
    },
]


PRACTICE_NETWORK_CHALLENGES = [
    {"id": 1, "question": "Which protocol and port encrypt web traffic between browser and server?", "options": ["HTTPS on Port 443", "HTTP on Port 80", "Open Wi-Fi on Port 21"], "correct": "HTTPS on Port 443", "explanation": "HTTPS wraps HTTP in TLS over standard port 443."},
    {"id": 2, "question": "What translates human-friendly domain names like `cyberlearn.example` into numeric IP addresses?", "options": ["DNS (Domain Name System)", "GPU Framebuffer", "Local Printer Queue"], "correct": "DNS (Domain Name System)", "explanation": "DNS resolves readable domain names to server IP addresses."},
    {"id": 3, "question": "Which device connects your local home network (LAN) to your ISP / internet and must have its default admin login changed?", "options": ["Router", "USB Mouse", "Audio Speaker"], "correct": "Router", "explanation": "Securing your router's admin password, firmware, and WPA2/WPA3 protects every device behind it."},
    {"id": 4, "question": "What inspects incoming and outgoing packets against allow/block rules?", "options": ["Firewall", "PDF Reader", "Font Pack"], "correct": "Firewall", "explanation": "Firewalls enforce traffic filtering rules to block unsolicited connections."},
    {"id": 5, "question": "Which network practice isolates guest smart TVs from reaching student laptops?", "options": ["Network / VLAN Segmentation", "Using `admin/admin` everywhere", "Setting Wi-Fi to Open"], "correct": "Network / VLAN Segmentation", "explanation": "Segmentation limits lateral movement across separate zones."},
    {"id": 6, "question": "What does `192.168.1.25` typically represent?", "options": ["A private local LAN IPv4 address", "A 128-bit IPv6 public key", "A SHA-256 hash"], "correct": "A private local LAN IPv4 address", "explanation": "192.168.x.x is reserved for private local area networks behind routers."},
]
