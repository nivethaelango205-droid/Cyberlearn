"""
CyberLearn - Beginner Study Materials Seed Data
-----------------------------------------------
Provides 18 genuinely new, beginner-friendly study material guides organized across
4 foundational modules:
  1. Computer & Internet Fundamentals (5 topics)
  2. Cybersecurity Fundamentals (5 topics)
  3. Digital Safety (5 topics)
  4. Networking Basics (3 topics)
"""

BEGINNER_STUDY_MATERIALS_DATA = [
    # =========================================================================
    # MODULE 1: Computer & Internet Fundamentals
    # =========================================================================
    {
        "module_number": 1,
        "module_title": "Computer & Internet Fundamentals",
        "topic_order": 1,
        "slug": "how-the-internet-works",
        "title": "How the Internet Works",
        "summary": "Discover how devices around the world exchange messages through cables, routers, and small data packets.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "The Internet is a massive global network of interconnected computers, servers, undersea fiber-optic cables, "
            "and wireless links. Whenever you open a webpage or send a message, your device breaks that information into "
            "tiny numbered pieces called packets.\n\n"
            "Each packet travels across routers—specialized traffic controllers on the network—that choose the fastest "
            "available path to the destination server. When all packets arrive, the receiving computer reassembles them "
            "in the correct order so you see the complete webpage, photo, or video."
        ),
        "key_concepts": [
            "The Internet is a network of networks connected by cables, routers, and wireless towers.",
            "Data travels in small packets rather than one giant continuous stream.",
            "Routers forward each packet hop-by-hop toward its destination.",
            "TCP/IP rules ensure packets arrive accurately and in the right order.",
        ],
        "real_world_example": (
            "Sending a 10-page project report by postal mail in 10 separate numbered envelopes: even if two envelopes "
            "take different highway routes, the receiver uses the page numbers to put the report back together."
        ),
        "safety_tip": (
            "Because packets pass through many intermediate routers, always prefer encrypted connections (HTTPS or VPN) "
            "so outsiders on the path cannot read your data."
        ),
    },
    {
        "module_number": 1,
        "module_title": "Computer & Internet Fundamentals",
        "topic_order": 2,
        "slug": "what-is-an-ip-address",
        "title": "What is an IP Address?",
        "summary": "Learn why every device online needs an Internet Protocol (IP) address to send and receive information.",
        "difficulty": "Beginner",
        "estimated_minutes": 5,
        "content_body": (
            "An IP (Internet Protocol) address is a unique numerical label assigned to a device connected to a network. "
            "Just like a home street address tells a delivery driver where to drop off a parcel, an IP address tells "
            "routers where to send your requested webpage or video.\n\n"
            "There are two main versions in use today: IPv4 (four numbers separated by dots, like 192.168.1.10) and "
            "IPv6 (a much longer hexadecimal format created because the world ran low on IPv4 addresses). Networks also "
            "distinguish between private IPs used inside your home/campus Wi-Fi and public IPs visible on the wider Internet."
        ),
        "key_concepts": [
            "IPv4 uses 32-bit addresses written as four dot-separated numbers (0–255).",
            "IPv6 uses 128-bit addresses to support billions of modern phones, laptops, and IoT devices.",
            "Private IP addresses identify devices inside a local Wi-Fi network.",
            "Public IP addresses identify your router or network on the global Internet.",
        ],
        "real_world_example": (
            "Your campus laptop might have the private IP 192.168.1.24 inside the hostel Wi-Fi, while the hostel "
            "gateway shares a single public IP address when reaching websites outside."
        ),
        "safety_tip": (
            "Avoid sharing your public IP address in untrusted gaming lobbies or public forums, as attackers can use it "
            "to target your home router with nuisance traffic."
        ),
    },
    {
        "module_number": 1,
        "module_title": "Computer & Internet Fundamentals",
        "topic_order": 3,
        "slug": "what-is-dns",
        "title": "What is DNS?",
        "summary": "Understand how the Domain Name System acts as the Internet's phonebook by translating names into IPs.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Humans remember names like cyberlearn.edu easily, whereas computers communicate using numerical IP addresses. "
            "The Domain Name System (DNS) bridges that gap by automatically translating human-friendly domain names "
            "into the exact IP address of the server hosting the site.\n\n"
            "When you type a website name into your browser, your device first checks its local cache, then asks a DNS "
            "resolver (often run by your ISP or a privacy-focused DNS provider). Within milliseconds, the resolver "
            "returns the IP address so your browser can connect."
        ),
        "key_concepts": [
            "DNS translates readable domain names into machine-readable IP addresses.",
            "DNS caching saves recent lookups so repeat visits load faster.",
            "Recursive DNS resolvers query root, TLD (.com/.edu), and authoritative servers.",
            "Encrypted DNS (DoH / DoT) hides your domain lookups from local snooping.",
        ],
        "real_world_example": (
            "Instead of memorizing a friend's 10-digit phone number, you tap their name in your phone contacts—DNS "
            "performs that same lookup for every website you visit."
        ),
        "safety_tip": (
            "Attackers sometimes use fake DNS responses or lookalike domains (typosquatting). Always double-check the "
            "exact spelling of a website address before signing in."
        ),
    },
    {
        "module_number": 1,
        "module_title": "Computer & Internet Fundamentals",
        "topic_order": 4,
        "slug": "http-vs-https",
        "title": "HTTP vs HTTPS",
        "summary": "Compare plain HTTP and encrypted HTTPS so you know when a website protects your logins and forms.",
        "difficulty": "Beginner",
        "estimated_minutes": 5,
        "content_body": (
            "HTTP (Hypertext Transfer Protocol) is the standard language browsers and web servers use to request and "
            "deliver web pages. However, standard HTTP sends everything—including passwords and form inputs—in plain "
            "readable text across the network.\n\n"
            "HTTPS (HTTP Secure) adds TLS (Transport Layer Security) encryption on top of HTTP. Before any personal "
            "data is sent, your browser verifies the website's digital certificate and establishes an encrypted tunnel "
            "so eavesdroppers cannot read or tamper with the traffic."
        ),
        "key_concepts": [
            "HTTP transmits web data in plain text without encryption.",
            "HTTPS uses TLS encryption to scramble data in transit.",
            "Digital certificates prove the server genuinely belongs to the domain you visited.",
            "HTTPS protects confidentiality and integrity—not whether a site itself is honest.",
        ],
        "real_world_example": (
            "HTTP is like writing your bank PIN on an open postcard; HTTPS is like sealing it inside a tamper-proof "
            "locked envelope that only the verified recipient can open."
        ),
        "safety_tip": (
            "Never enter a password, payment card, or personal ID on a page showing a 'Not Secure' HTTP warning in "
            "your browser's address bar."
        ),
    },
    {
        "module_number": 1,
        "module_title": "Computer & Internet Fundamentals",
        "topic_order": 5,
        "slug": "how-websites-communicate-with-servers",
        "title": "How Websites Communicate with Servers",
        "summary": "Follow the request-response cycle between your browser (client) and the backend web server.",
        "difficulty": "Beginner",
        "estimated_minutes": 7,
        "content_body": (
            "Every website interaction follows a client-server model. Your web browser acts as the client that asks "
            "for resources, and a remote computer called a web server listens for those requests and sends back "
            "responses.\n\n"
            "When you click a link or submit a login form, the browser sends an HTTP/HTTPS request (such as GET to read "
            "a page or POST to submit data). The server processes the request, fetches any needed records from a "
            "database, and replies with an HTTP status code (like 200 OK or 404 Not Found) plus HTML, CSS, and data."
        ),
        "key_concepts": [
            "Client = your browser or mobile app; Server = remote system serving pages and data.",
            "GET requests retrieve information; POST requests submit form data to the server.",
            "HTTP status codes summarize the result (200 OK, 302 Redirect, 404 Not Found, 500 Error).",
            "Session cookies help servers remember that you are signed in across page clicks.",
        ],
        "real_world_example": (
            "Ordering at a restaurant: you (the client) send a written order (HTTP request) to the kitchen (the server), "
            "which checks ingredients (the database) and brings back your meal (HTTP response)."
        ),
        "safety_tip": (
            "Always log out of shared lab or library computers so your active session cookie cannot be reused by "
            "the next person who opens that browser."
        ),
    },

    # =========================================================================
    # MODULE 2: Cybersecurity Fundamentals
    # =========================================================================
    {
        "module_number": 2,
        "module_title": "Cybersecurity Fundamentals",
        "topic_order": 1,
        "slug": "what-is-cybersecurity",
        "title": "What is Cybersecurity?",
        "summary": "Learn the core purpose of cybersecurity and how the CIA Triad protects everyday digital life.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Cybersecurity is the practice of protecting computers, mobile devices, networks, software, and personal "
            "data from unauthorized access, theft, or disruption. Whether you are checking college grades, shopping "
            "online, or backing up photos, cybersecurity keeps your digital identity safe.\n\n"
            "Security professionals organize protection around the CIA Triad: Confidentiality (only authorized people "
            "can view data), Integrity (data stays accurate and unaltered), and Availability (systems and files work "
            "reliably whenever you need them)."
        ),
        "key_concepts": [
            "Confidentiality prevents unauthorized viewing of private data.",
            "Integrity ensures files and records are not secretly modified.",
            "Availability guarantees reliable access to apps, portals, and backups.",
            "Good security combines technology (updates, MFA) with smart user habits.",
        ],
        "real_world_example": (
            "Your university exam portal uses passwords (Confidentiality), digital grade checks (Integrity), and "
            "redundant servers during result day (Availability)."
        ),
        "safety_tip": (
            "Turn on automatic operating system and browser updates—many real-world attacks exploit old bugs that "
            "developers have already fixed."
        ),
    },
    {
        "module_number": 2,
        "module_title": "Cybersecurity Fundamentals",
        "topic_order": 2,
        "slug": "types-of-cyber-threats",
        "title": "Types of Cyber Threats",
        "summary": "Recognize the most common threat categories targeting students, homes, and organizations today.",
        "difficulty": "Beginner",
        "estimated_minutes": 7,
        "content_body": (
            "Cyber threats come in several distinct forms, each with a different goal. Social engineering tricks people "
            "into handing over secrets (such as phishing emails or fake tech-support calls). Technical attacks target "
            "software flaws, weak passwords, or unencrypted connections.\n\n"
            "Other common threats include credential stuffing (reusing leaked passwords across multiple sites), "
            "Denial-of-Service (DoS) floods that overwhelm a website, and insider mistakes such as accidentally emailing "
            "a private spreadsheet to the wrong recipient."
        ),
        "key_concepts": [
            "Phishing & Social Engineering manipulate human trust rather than breaking code.",
            "Credential Stuffing exploits password reuse across breached websites.",
            "Malware infections steal data, spy on activity, or lock files for ransom.",
            "Denial-of-Service (DoS) attacks overload servers so legitimate users cannot connect.",
        ],
        "real_world_example": (
            "A student receives an urgent SMS claiming their scholarship will be canceled unless they 'verify' their "
            "bank login—this is a social engineering threat (smishing)."
        ),
        "safety_tip": (
            "Never reuse the same password across sites, and always verify urgent financial or account requests through "
            "an official app or phone number."
        ),
    },
    {
        "module_number": 2,
        "module_title": "Cybersecurity Fundamentals",
        "topic_order": 3,
        "slug": "malware-virus-and-ransomware-basic-concepts",
        "title": "Malware, Virus and Ransomware – Basic Concepts",
        "summary": "Tell apart malware families—viruses, worms, trojans, spyware, and ransomware—in simple terms.",
        "difficulty": "Beginner",
        "estimated_minutes": 7,
        "content_body": (
            "Malware (short for malicious software) is any program designed to harm, spy on, or hijack a device. "
            "A computer virus attaches itself to a clean file or program and spreads when you open or share that file. "
            "A worm can spread automatically across a network without needing you to click anything.\n\n"
            "A Trojan disguises itself as useful software (like a free game mod or cracked PDF tool) to sneak inside. "
            "Ransomware is one of the most destructive forms: it encrypts your personal documents and photos and demands "
            "payment for the unlock key."
        ),
        "key_concepts": [
            "Malware is the umbrella term for viruses, worms, trojans, spyware, and ransomware.",
            "Viruses need a host file and user action to spread; worms self-propagate across networks.",
            "Trojans trick users into installing them by pretending to be legitimate apps.",
            "Ransomware locks files via encryption and demands payment—offline backups defeat it.",
        ],
        "real_world_example": (
            "Downloading a 'free cracked textbook viewer' from a random pop-up site that secretly installs a Trojan "
            "and locks your assignment folder with ransomware."
        ),
        "safety_tip": (
            "Download apps only from official app stores or verified vendor websites, keep antivirus enabled, and "
            "back up important assignments to an offline drive or trusted cloud storage."
        ),
    },
    {
        "module_number": 2,
        "module_title": "Cybersecurity Fundamentals",
        "topic_order": 4,
        "slug": "firewall-how-it-works",
        "title": "Firewall – How It Works",
        "summary": "See how network and host firewalls inspect incoming and outgoing traffic using security rules.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "A firewall is a digital security guard positioned between your device or private network and the outside "
            "Internet. It inspects incoming and outgoing network packets and decides whether to allow or block them "
            "based on a defined set of security rules.\n\n"
            "Firewalls can examine IP addresses, port numbers, and connection states (stateful inspection). Most modern "
            "operating systems include a built-in software firewall (host firewall), while home routers and campus "
            "gateways run network firewalls to protect many devices at once."
        ),
        "key_concepts": [
            "Firewalls filter traffic based on rules (allow, block, or log).",
            "Host firewalls protect an individual laptop or phone; network firewalls guard a whole LAN.",
            "Rules commonly check source/destination IP, protocol (TCP/UDP), and port number.",
            "Default-deny inbound rules block unsolicited outside connections automatically.",
        ],
        "real_world_example": (
            "A building security desk that checks visitor badges: invited deliveries (your web browser's requested "
            "page) enter, while unknown strangers knocking on random doors (unsolicited ports) are turned away."
        ),
        "safety_tip": (
            "Keep your operating system's built-in firewall turned ON—especially when connecting your laptop to campus, "
            "cafe, or airport Wi-Fi networks."
        ),
    },
    {
        "module_number": 2,
        "module_title": "Cybersecurity Fundamentals",
        "topic_order": 5,
        "slug": "encryption-and-decryption-beginner-introduction",
        "title": "Encryption and Decryption – Beginner Introduction",
        "summary": "Understand how readable plaintext is scrambled into ciphertext and unlocked only with the right key.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Encryption is the process of converting readable information (plaintext) into an unreadable scrambled form "
            "(ciphertext) using a mathematical algorithm and a secret key. Decryption is the reverse process: using the "
            "matching key to turn ciphertext back into readable plaintext.\n\n"
            "Modern systems use two main approaches: symmetric encryption (one shared key locks and unlocks data very "
            "fast, great for disk encryption) and asymmetric encryption (a public key locks data and only the matching "
            "private key unlocks it, great for secure Internet handshakes)."
        ),
        "key_concepts": [
            "Plaintext = original readable data; Ciphertext = scrambled unreadable data.",
            "Symmetric encryption uses the same secret key for both locking and unlocking.",
            "Asymmetric encryption uses a mathematically linked Public Key and Private Key.",
            "Encryption protects data at rest (laptop storage) and data in transit (HTTPS/chats).",
        ],
        "real_world_example": (
            "Full-disk encryption (like BitLocker or FileVault) scrambles your laptop's hard drive so even if your "
            "device is lost, nobody can read your files without your login key."
        ),
        "safety_tip": (
            "Enable device encryption and screen-lock passcodes on both your laptop and smartphone to protect stored "
            "documents if a device is stolen."
        ),
    },

    # =========================================================================
    # MODULE 3: Digital Safety
    # =========================================================================
    {
        "module_number": 3,
        "module_title": "Digital Safety",
        "topic_order": 1,
        "slug": "creating-strong-passwords",
        "title": "Creating Strong Passwords",
        "summary": "Build memorable, attack-resistant passphrases and stop credential reuse across your accounts.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Weak passwords like 'password123', birthdates, or your own name can be guessed by automated cracking tools "
            "in less than a second. Length and unpredictability matter far more than confusing symbol substitutions.\n\n"
            "The easiest way to create a strong password is a passphrase: four or more unrelated random words combined "
            "with spaces or separators (for example, 'Velvet!Planet#River92Orbit') totaling at least 14 characters. "
            "Even more importantly, every account—especially email and banking—must have its own unique password."
        ),
        "key_concepts": [
            "Length beats complexity alone: aim for 14+ characters.",
            "Use unique passwords for every site so one breach never compromises other accounts.",
            "Passphrases made of unrelated words are easy for humans to remember and hard to crack.",
            "Password managers safely generate and remember unique credentials for you.",
        ],
        "real_world_example": (
            "Replacing 'Rahul2005' with a unique 4-word passphrase stored in a password manager prevents attackers from "
            "breaking into your primary email even if a gaming forum suffers a leak."
        ),
        "safety_tip": (
            "Never save your main email or banking passwords on a shared browser profile, and never share passwords "
            "over chat messages."
        ),
    },
    {
        "module_number": 3,
        "module_title": "Digital Safety",
        "topic_order": 2,
        "slug": "multi-factor-authentication-mfa",
        "title": "Multi-Factor Authentication (MFA)",
        "summary": "Add a second verification layer so stolen passwords alone cannot unlock your accounts.",
        "difficulty": "Beginner",
        "estimated_minutes": 5,
        "content_body": (
            "Multi-Factor Authentication (MFA) requires two or more independent proofs of identity before granting "
            "access. Those proofs fall into three categories: something you know (a password or PIN), something you "
            "have (an authenticator app or hardware security key), and something you are (fingerprint or face scan).\n\n"
            "Even if an attacker steals your password in a data breach, MFA stops them from signing in because they "
            "do not possess your second factor. Authenticator apps (TOTP) and hardware keys are much stronger than "
            "SMS text codes, which can be targeted by SIM-swapping."
        ),
        "key_concepts": [
            "MFA combines at least two distinct factors: Knowledge, Possession, or Inherence.",
            "Authenticator apps and hardware keys resist phishing better than SMS OTPs.",
            "Backup recovery codes should be stored offline in a safe place.",
            "Never approve an unexpected MFA push prompt you did not trigger (MFA fatigue defense).",
        ],
        "real_world_example": (
            "Entering your college portal password (something you know) and then typing the 6-digit rotating code from "
            "your phone's authenticator app (something you have)."
        ),
        "safety_tip": (
            "Turn on MFA first on your primary email account—because anyone who controls your email can reset "
            "passwords on all your other accounts."
        ),
    },
    {
        "module_number": 3,
        "module_title": "Digital Safety",
        "topic_order": 3,
        "slug": "safe-browsing-practices",
        "title": "Safe Browsing Practices",
        "summary": "Adopt everyday browser habits that block malicious downloads, fake pop-ups, and scam redirects.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Your web browser is your main window to the Internet—and also a frequent target for deceptive ads, fake "
            "software update pop-ups, and malicious extensions. Safe browsing starts with verifying the exact domain "
            "name in the address bar and checking for HTTPS before entering any data.\n\n"
            "Keep your browser updated automatically, remove unused extensions that ask for broad permissions ('read "
            "and change all your data on all websites'), and avoid downloading executable files (.exe, .apk, .dmg) from "
            "unfamiliar search ads or shortened links."
        ),
        "key_concepts": [
            "Check the exact domain name (to the left of the first single '/') before logging in.",
            "Ignore 'Your browser/Flash/antivirus is out of date' pop-up banners.",
            "Audit browser extensions regularly and uninstall ones you do not recognize.",
            "Use built-in Safe Browsing / SmartScreen protections in modern browsers.",
        ],
        "real_world_example": (
            "A search ad mimics a popular PDF converter site and offers a 'Download_Setup.exe' installer—checking the "
            "real URL reveals a lookalike domain instead of the official vendor."
        ),
        "safety_tip": (
            "Bookmark your college portal, bank, and email login pages so you never rely on search engine ads or "
            "links inside random emails."
        ),
    },
    {
        "module_number": 3,
        "module_title": "Digital Safety",
        "topic_order": 4,
        "slug": "public-wi-fi-safety",
        "title": "Public Wi-Fi Safety",
        "summary": "Stay safe on cafe, airport, and hotel hotspots by spotting rogue networks and protecting traffic.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Free public Wi-Fi in cafes, railway stations, and airports is convenient, but anyone nearby on the same "
            "open network may attempt to sniff unencrypted traffic or set up a fake 'Evil Twin' hotspot with a name "
            "almost identical to the venue's real Wi-Fi.\n\n"
            "To stay safe, confirm the exact Wi-Fi name with staff, turn off 'Auto-Connect' to open networks, disable "
            "file sharing and AirDrop for everyone, and avoid accessing sensitive banking or exam portals on untrusted "
            "Wi-Fi unless you use a trusted VPN or your phone's mobile hotspot."
        ),
        "key_concepts": [
            "Open public Wi-Fi lacks strong isolation between nearby strangers on the same network.",
            "Evil Twin hotspots impersonate legitimate venue names like 'Cafe_Free_WiFi'.",
            "Turn off automatic Wi-Fi connection and local file sharing on public networks.",
            "Use mobile data or a reputable VPN for sensitive accounts when traveling.",
        ],
        "real_world_example": (
            "Seeing two networks at an airport—'Airport_Official_WiFi' and 'Airport_Free_5G'—and verifying with the "
            "information desk before connecting."
        ),
        "safety_tip": (
            "After leaving a cafe or hotel, choose 'Forget This Network' on your phone or laptop so your device does "
            "not silently reconnect to a spoofed hotspot later."
        ),
    },
    {
        "module_number": 3,
        "module_title": "Digital Safety",
        "topic_order": 5,
        "slug": "social-media-privacy-settings",
        "title": "Social Media Privacy Settings",
        "summary": "Lock down oversharing risks, location tags, and third-party app permissions on social platforms.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Public social media posts often reveal more than you realize: birthdates, hometowns, pet names, school "
            "IDs, and real-time travel locations. Attackers gather these clues (Open-Source Intelligence) to guess "
            "security questions or craft convincing phishing messages.\n\n"
            "Reviewing your privacy settings takes five minutes: set profile visibility to Friends/Followers only, "
            "disable automatic location tagging on photos, require approval before others tag you in posts, and revoke "
            "access for old quiz or third-party apps connected to your account."
        ),
        "key_concepts": [
            "Limit personal details (birthdate, phone, student ID) from public profiles.",
            "Disable real-time GPS geotagging on photos shared publicly.",
            "Audit 'Connected Apps & Websites' and remove old third-party logins.",
            "Enable login alerts and MFA on every social media account.",
        ],
        "real_world_example": (
            "Posting a photo of a new college ID card or boarding pass online exposes barcodes and personal numbers "
            "that scammers can misuse."
        ),
        "safety_tip": (
            "Run a quick privacy checkup once every semester on your social apps and never answer 'fun viral quizzes' "
            "that ask for your first pet, mother's maiden name, or hometown."
        ),
    },

    # =========================================================================
    # MODULE 4: Networking Basics
    # =========================================================================
    {
        "module_number": 4,
        "module_title": "Networking Basics",
        "topic_order": 1,
        "slug": "lan-wan-and-man",
        "title": "LAN, WAN and MAN",
        "summary": "Compare Local, Metropolitan, and Wide Area Networks by geographic scale, speed, and ownership.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Computer networks are commonly grouped by the physical area they cover:\n"
            "• LAN (Local Area Network): Connects devices in a small area such as a home, classroom, or office building "
            "using Ethernet cables and Wi-Fi. It offers very high speed and low delay.\n"
            "• MAN (Metropolitan Area Network): Spans a city or large university campus, linking multiple LANs together "
            "via high-capacity fiber lines.\n"
            "• WAN (Wide Area Network): Covers countries or the entire globe—the Internet itself is the largest WAN."
        ),
        "key_concepts": [
            "LAN = single room, home, or building (high speed, private ownership).",
            "MAN = city-wide or multi-building campus network linking several LANs.",
            "WAN = nationwide or global network connecting distant cities and continents.",
            "Security boundaries (firewalls) typically sit where a private LAN meets a public WAN.",
        ],
        "real_world_example": (
            "Your computer lab's 30 PCs form a LAN; all departments across your city campus form a MAN; and connecting "
            "to cloud servers in another country uses a WAN."
        ),
        "safety_tip": (
            "Separate guest devices onto a Guest Wi-Fi LAN at home so visitors' phones cannot reach your personal "
            "laptop or smart-home devices."
        ),
    },
    {
        "module_number": 4,
        "module_title": "Networking Basics",
        "topic_order": 2,
        "slug": "router-and-switch",
        "title": "Router and Switch",
        "summary": "Learn the difference between a switch connecting local devices and a router connecting networks.",
        "difficulty": "Beginner",
        "estimated_minutes": 6,
        "content_body": (
            "Switches and routers both move network traffic, but they work at different layers and serve different "
            "jobs. A **Switch** operates inside a single LAN: it connects computers, printers, and access points "
            "together and forwards frames directly to the right port using MAC addresses.\n\n"
            "A **Router** connects different networks together—for example, linking your home LAN to your ISP's WAN. "
            "It reads IP addresses to decide the best path across networks and often provides NAT, DHCP, and a built-in "
            "firewall."
        ),
        "key_concepts": [
            "A Switch connects devices within the same LAN using hardware MAC addresses.",
            "A Router connects separate networks together using logical IP addresses.",
            "Home 'Wi-Fi routers' actually combine a router, small switch, firewall, and wireless access point.",
            "Changing default admin passwords on routers is critical for home network security.",
        ],
        "real_world_example": (
            "Inside an office, an internal mail cart (Switch) delivers folders between desks on the same floor, while "
            "the postal courier (Router) routes packages between different cities."
        ),
        "safety_tip": (
            "Log into your home router settings, replace the factory default admin password, use WPA2/WPA3 Wi-Fi "
            "encryption, and install router firmware updates."
        ),
    },
    {
        "module_number": 4,
        "module_title": "Networking Basics",
        "topic_order": 3,
        "slug": "mac-address",
        "title": "MAC Address",
        "summary": "Understand how every network card has a physical MAC hardware identifier for local delivery.",
        "difficulty": "Beginner",
        "estimated_minutes": 5,
        "content_body": (
            "A MAC (Media Access Control) address is a 48-bit hardware identifier burned into a device's network "
            "interface card (Wi-Fi or Ethernet adapter) by the manufacturer. It is usually written as six pairs of "
            "hexadecimal digits separated by colons or hyphens, such as 3C:22:FB:9A:14:08.\n\n"
            "While an IP address can change every time you join a new Wi-Fi network, a MAC address identifies the "
            "physical network adapter on the local LAN so switches know which device should receive each frame. Modern "
            "phones also use MAC randomization on public Wi-Fi to protect your privacy from tracking."
        ),
        "key_concepts": [
            "MAC stands for Media Access Control—a 48-bit hexadecimal hardware address.",
            "Switches use MAC address tables to deliver frames inside a local network.",
            "IP addresses work across networks (Layer 3); MAC addresses work on the local link (Layer 2).",
            "Modern iOS, Android, and Windows devices support randomized MAC addresses on public Wi-Fi.",
        ],
        "real_world_example": (
            "Your laptop's MAC address is like its permanent hardware serial plate, whereas its IP address is like a "
            "temporary hotel room number assigned when you check in."
        ),
        "safety_tip": (
            "Keep 'Random Hardware Addresses / Private Wi-Fi Address' enabled on your phone when using public hotspots "
            "so stores and advertisers cannot track your movement across locations."
        ),
    },
]
