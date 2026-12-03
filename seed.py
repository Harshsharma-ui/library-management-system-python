"""
Granthify - Database Initializer & Seed Script
Populates default administrator, student demo accounts, 28 academic & general books
with Table of Contents and Chapter 1 sample excerpts, and baseline circulation records.
"""

from datetime import date, timedelta
from app import create_app, db
from app.models import User, Book, IssueRecord, ActivityLog
from app.utils import ensure_schema_columns


def seed_database(target_app=None):
    """Initialize tables and populate comprehensive demo data."""
    app_instance = target_app or create_app('default')

    with app_instance.app_context():
        db.create_all()
        ensure_schema_columns()

        # 1. Seed Default Admin Account
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@granthify.edu',
                full_name='Security Administrator',
                role='admin',
                is_active=True
            )
            admin_user.set_password('AdminPassword123!')
            db.session.add(admin_user)
            print("[+] Created Default Admin Account: 'admin' / 'AdminPassword123!'")

        # 2. Seed Demo Student Accounts (with anonymized names & no real phone numbers)
        student_user = User.query.filter_by(username='cyber_student').first()
        if not student_user:
            student_user = User(
                username='cyber_student',
                email='student@granthify.edu',
                full_name='Alex Mercer',
                roll_number='23CYBER042',
                phone=None,
                role='student',
                is_active=True
            )
            student_user.set_password('StudentPass123!')
            db.session.add(student_user)
            print("[+] Created Demo Student Account: 'cyber_student' / 'StudentPass123!'")

        student_user2 = User.query.filter_by(username='rohan_verma').first()
        if not student_user2:
            student_user2 = User(
                username='rohan_verma',
                email='rohan@granthify.edu',
                full_name='Rohan Verma',
                roll_number='23CYBER018',
                phone=None,
                role='student',
                is_active=True
            )
            student_user2.set_password('StudentPass123!')
            db.session.add(student_user2)

        db.session.commit()

        # 3. Seed Expanded Academic & General Library Catalog (28 Books)
        books_data = [
            {
                "title": "Computer Networking: A Top-Down Approach (8th Edition)",
                "author": "James F. Kurose, Keith W. Ross",
                "isbn": "978-0136681557",
                "category": "Networking",
                "total_copies": 5,
                "available_copies": 5,
                "shelf_location": "NET-R1-S1",
                "description": "Top-down tour of computer communications spanning application layer protocols (HTTP/DNS), transport layer (TCP/UDP), network routing, and link layer.",
                "table_of_contents": (
                    "Preface & Roadmap\n"
                    "Chapter 1: Computer Networks and the Internet\n"
                    "  1.1 What Is the Internet?\n"
                    "  1.2 The Network Edge\n"
                    "  1.3 The Network Core (Packet & Circuit Switching)\n"
                    "  1.4 Delay, Loss, and Throughput in Packet-Switched Networks\n"
                    "  1.5 Protocol Layers and Their Service Models\n"
                    "  1.6 Networks Under Attack\n"
                    "Chapter 2: Application Layer (HTTP, SMTP, DNS, P2P)\n"
                    "Chapter 3: Transport Layer (UDP, Reliable Data Transfer, TCP)\n"
                    "Chapter 4: The Network Layer: Data Plane\n"
                    "Chapter 5: The Network Layer: Control Plane\n"
                    "Chapter 6: The Link Layer and LANs\n"
                    "Chapter 7: Wireless and Mobile Networks\n"
                    "Chapter 8: Security in Computer Networks"
                ),
                "sample_excerpt": (
                    "Page 1 — Title & Preface\n"
                    "Computer Networking: A Top-Down Approach (8th Edition)\n"
                    "James F. Kurose & Keith W. Ross\n\n"
                    "Welcome to the top-down approach to computer networking. Rather than beginning at the physical wire and working upward, "
                    "we start where users interact every day: network applications like web browsers, DNS, and streaming media, then trace "
                    "packets downward through transport, routing, and physical links.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Chapter 1: Computer Networks and the Internet\n"
                    "1.1 What Is the Internet?\n\n"
                    "At the nuts-and-bolts level, the Internet is a global network of billions of interconnected computing devices—called hosts "
                    "or end systems—running network applications. End systems are connected by communication links (fiber, copper, radio spectrum) "
                    "and packet switches (routers and link-layer switches).\n\n"
                    "When one end system has data to send to another, it segments the data and adds header bytes to each segment. The resulting "
                    "packages of information, known as packets, are forwarded across routers to their destination.\n\n"
                    "---PAGE---\n"
                    "Page 3 — 1.2 The Network Edge & 1.3 The Network Core\n\n"
                    "End systems sit at the edge of the Internet and run distributed client-server or peer-to-peer programs. Inside the network core, "
                    "packet switching shares link capacity dynamically across users using store-and-forward transmission—unlike traditional circuit "
                    "switching which reserves dedicated bandwidth end-to-end.\n\n"
                    "Key Formula Preview: Total nodal delay = d_proc + d_queue + d_trans + d_prop."
                )
            },
            {
                "title": "Applied Cryptography: Protocols, Algorithms, and Source Code in C",
                "author": "Bruce Schneier",
                "isbn": "978-1119096726",
                "category": "Cyber Security",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "SEC-R1-S1",
                "description": "Definitive work on modern cryptography covering symmetric ciphers, public key algorithms, cryptographic protocols, and implementation caveats.",
                "table_of_contents": (
                    "Foreword & Foundations\n"
                    "Part I: Cryptographic Protocols\n"
                    "  Chapter 1: Foundations (Terminology, Steganography, Substitution)\n"
                    "  Chapter 2: Protocol Building Blocks\n"
                    "  Chapter 3: Basic Protocols (Key Exchange, Authentication)\n"
                    "Part II: Cryptographic Techniques\n"
                    "  Chapter 7: Key Length & Entropy\n"
                    "Part III: Cryptographic Algorithms\n"
                    "  Chapter 12: Data Encryption Standard (DES) & Block Modes\n"
                    "  Chapter 18: One-Way Hash Functions\n"
                    "  Chapter 19: Public-Key Algorithms (RSA, Diffie-Hellman)"
                ),
                "sample_excerpt": (
                    "Page 1 — Preface & Scope\n"
                    "Applied Cryptography: Protocols, Algorithms, and Source Code in C\n"
                    "Bruce Schneier\n\n"
                    "Cryptography is no longer the exclusive domain of spies and militaries. Every authenticated login, encrypted TLS session, "
                    "and password hash relies on mathematical primitives designed to remain unbroken even when the algorithm itself is public.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Chapter 1: Foundations\n"
                    "1.1 Terminology\n\n"
                    "A message is plaintext (cleartext). Disguising a message so as to hide its substance is encryption; the encrypted message is "
                    "ciphertext. Turning ciphertext back into plaintext is decryption. Kerckhoffs's Principle states that the security of a "
                    "cryptosystem must depend only on the secrecy of the key, not on hiding the algorithm.\n\n"
                    "---PAGE---\n"
                    "Page 3 — Symmetric vs. Public-Key Systems\n\n"
                    "Symmetric algorithms (such as AES) share a single secret key between Alice and Bob for both encryption and decryption. "
                    "Public-key algorithms use mathematically paired keys: a public key anyone may use to encrypt, and a private key kept secret."
                )
            },
            {
                "title": "The Web Application Hacker's Handbook: Finding and Exploiting Security Flaws",
                "author": "Dafydd Stuttard, Marcus Pinto",
                "isbn": "978-1118026472",
                "category": "Cyber Security",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "SEC-R1-S2",
                "description": "Comprehensive guide to dissecting, assessing, and remediating vulnerabilities in web applications, including SQL injection, XSS, and authentication bypasses.",
                "table_of_contents": (
                    "Chapter 1: Web Application (In)security\n"
                    "Chapter 2: Core Defense Mechanisms\n"
                    "Chapter 3: Web Application Technologies\n"
                    "Chapter 4: Mapping the Application\n"
                    "Chapter 5: Bypassing Client-Side Controls\n"
                    "Chapter 6: Attacking Authentication\n"
                    "Chapter 7: Attacking Session Management\n"
                    "Chapter 8: Attacking Access Controls\n"
                    "Chapter 9: Attacking Data Stores (SQL Injection)\n"
                    "Chapter 12: Cross-Site Scripting (XSS)"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Web Application (In)security\n\n"
                    "Modern web applications carry the keys to institutional databases over public HTTP ports 80 and 443. Traditional network "
                    "firewalls cannot stop attacks embedded inside legitimate-looking web requests.\n\n"
                    "---PAGE---\n"
                    "Page 2 — The Core Security Problem\n\n"
                    "Almost every web vulnerability traces back to a single root rule: Users can submit arbitrary input. Whenever an application "
                    "trusts user-supplied parameters without strict validation, parameterized queries, and output encoding, attackers can hijack logic."
                )
            },
            {
                "title": "Practical Malware Analysis: The Hands-On Guide to Dissecting Malicious Software",
                "author": "Michael Sikorski, Andrew Honig",
                "isbn": "978-1593272906",
                "category": "Cyber Security",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "SEC-R2-S1",
                "description": "Step-by-step introduction to static and dynamic malware reverse engineering using disassemblers, debuggers, and behavioral sandboxes.",
                "table_of_contents": (
                    "Chapter 0: Malware Analysis Primer\n"
                    "Chapter 1: Basic Static Techniques\n"
                    "Chapter 2: Malware Analysis in Virtual Machines\n"
                    "Chapter 3: Basic Dynamic Analysis\n"
                    "Chapter 4: A Crash Course in x86 Disassembly\n"
                    "Chapter 5: IDA Pro\n"
                    "Chapter 6: Recognizing C Code Constructs in Assembly"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 0: Malware Analysis Primer\n\n"
                    "When a security incident occurs, analysts must inspect unknown binaries safely to identify host indicators, network beacons, "
                    "and persistence mechanisms.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Chapter 1: Basic Static Techniques\n\n"
                    "Static analysis examines an executable without running it: computing SHA-256 hashes, inspecting readable ASCII/Unicode strings, "
                    "checking PE import tables, and detecting packers before entering an isolated VM sandbox."
                )
            },
            {
                "title": "CompTIA Security+ All-in-One Exam Guide (SY0-701)",
                "author": "Wm. Arthur Conklin, Gregory White",
                "isbn": "978-1265042455",
                "category": "Cyber Security",
                "total_copies": 5,
                "available_copies": 5,
                "shelf_location": "SEC-R2-S2",
                "description": "Core foundation covering cybersecurity fundamentals, network security controls, threat vectors, risk management, and identity management.",
                "table_of_contents": (
                    "Domain 1: General Security Concepts (CIA Triad, Zero Trust)\n"
                    "Domain 2: Threats, Vulnerabilities, and Mitigations\n"
                    "Domain 3: Security Architecture\n"
                    "Domain 4: Security Operations & Incident Response\n"
                    "Domain 5: Security Program Management & Compliance"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: General Security Concepts\n\n"
                    "Every security control enforces one or more pillars of the CIA Triad: Confidentiality (preventing unauthorized reads), "
                    "Integrity (preventing unauthorized modification), and Availability (ensuring timely access for authorized users)."
                )
            },
            {
                "title": "Hacking: The Art of Exploitation (2nd Edition)",
                "author": "Jon Erickson",
                "isbn": "978-1593271442",
                "category": "Cyber Security",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "SEC-R2-S3",
                "description": "Deep technical exploration of C memory layout, buffer overflows, format string bugs, shellcode, and defensive mitigations.",
                "table_of_contents": (
                    "0x100 Introduction\n"
                    "0x200 Programming (C, Memory Segmentation, Pointers)\n"
                    "0x300 Exploitation (Stack Overflows, Heap Exploits)\n"
                    "0x400 Networking & Sniffing\n"
                    "0x500 Shellcode & Countermeasures"
                ),
                "sample_excerpt": (
                    "Page 1 — 0x100 Introduction\n\n"
                    "True security mastery requires understanding systems from the inside out—seeing how source code compiles into machine instructions, "
                    "how memory frames sit on the stack, and how boundary assumptions fail."
                )
            },
            {
                "title": "Operating System Concepts (10th Edition)",
                "author": "Abraham Silberschatz, Peter B. Galvin, Greg Gagne",
                "isbn": "978-1119800361",
                "category": "Computer Science",
                "total_copies": 6,
                "available_copies": 6,
                "shelf_location": "CS-R1-S1",
                "description": "Foundational operating systems textbook covering kernel architecture, process concurrency, virtual memory management, file systems, and system security.",
                "table_of_contents": (
                    "Chapter 1: Introduction (What Operating Systems Do)\n"
                    "Chapter 2: Operating-System Structures\n"
                    "Chapter 3: Processes\n"
                    "Chapter 4: Threads & Concurrency\n"
                    "Chapter 5: CPU Scheduling\n"
                    "Chapter 6: Synchronization Tools\n"
                    "Chapter 9: Main Memory & Virtual Memory\n"
                    "Chapter 16: Security & Protection"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n"
                    "1.1 What Operating Systems Do\n\n"
                    "An operating system acts as an intermediary between a user of a computer and the computer hardware. Its dual goals are to execute "
                    "user programs conveniently and to allocate shared CPU, memory, and I/O resources efficiently and fairly.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Dual-Mode Operation & Kernel Space\n\n"
                    "To protect the system from errant or malicious user code, modern CPUs enforce user mode and kernel mode using a hardware mode bit, "
                    "requiring system calls for privileged hardware operations."
                )
            },
            {
                "title": "Introduction to Algorithms (CLRS 4th Edition)",
                "author": "Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest, Clifford Stein",
                "isbn": "978-0262046305",
                "category": "Computer Science",
                "total_copies": 5,
                "available_copies": 5,
                "shelf_location": "CS-R1-S2",
                "description": "Authoritative guide to data structures, graph theory algorithms, dynamic programming, NP-completeness, and algorithmic computational complexity.",
                "table_of_contents": (
                    "Chapter 1: The Role of Algorithms in Computing\n"
                    "Chapter 2: Getting Started (Insertion Sort, Divide-and-Conquer)\n"
                    "Chapter 3: Characterizing Running Times (Asymptotic Notation)\n"
                    "Chapter 7: Quicksort\n"
                    "Chapter 14: Dynamic Programming\n"
                    "Chapter 20: Elementary Graph Algorithms (BFS, DFS)\n"
                    "Chapter 34: NP-Completeness"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: The Role of Algorithms in Computing\n\n"
                    "Informally, an algorithm is any well-defined computational procedure that takes some value, or set of values, as input and produces "
                    "some value, or set of values, as output in finite time.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Algorithms as a Technology\n\n"
                    "Even with infinitely fast hardware, algorithmic complexity separates feasible software from unusable bottlenecks: an O(n log n) sort "
                    "processes 10 million records in seconds where an O(n^2) algorithm takes days."
                )
            },
            {
                "title": "Database System Concepts (7th Edition)",
                "author": "Abraham Silberschatz, Henry F. Korth, S. Sudarshan",
                "isbn": "978-0078022159",
                "category": "Computer Science",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "CS-R2-S1",
                "description": "Theoretical and practical foundations of relational databases, SQL queries, transaction atomicity, indexing architectures, and query optimization.",
                "table_of_contents": (
                    "Chapter 1: Introduction to Database Systems\n"
                    "Chapter 2: Introduction to the Relational Model\n"
                    "Chapter 3: Introduction to SQL\n"
                    "Chapter 6: Database Design Using the E-R Model\n"
                    "Chapter 7: Relational Database Design (Normalization)\n"
                    "Chapter 17: Transactions (ACID Properties)"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "A database-management system (DBMS) is a collection of interrelated data and a set of programs to access those data safely, "
                    "preventing redundancy, inconsistency, and partial-failure corruption via ACID transactions."
                )
            },
            {
                "title": "Computer Systems: A Programmer's Perspective (3rd Edition)",
                "author": "Randal E. Bryant, David R. O'Hallaron",
                "isbn": "978-0134092669",
                "category": "Computer Science",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "CS-R2-S2",
                "description": "Bridges hardware architecture and C programming: data representation, x86-64 assembly, processor pipelining, caching, linking, and virtual memory.",
                "table_of_contents": (
                    "Chapter 1: A Tour of Computer Systems\n"
                    "Chapter 2: Representing and Manipulating Information\n"
                    "Chapter 3: Machine-Level Representation of Programs\n"
                    "Chapter 6: The Memory Hierarchy\n"
                    "Chapter 9: Virtual Memory"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: A Tour of Computer Systems\n\n"
                    "Tracing the life of hello.c reveals how source text passes through preprocessing, compilation, assembly, and linking before becoming "
                    "an executable ELF binary scheduled by the kernel across CPU registers, L1/L2 caches, and DRAM."
                )
            },
            {
                "title": "Compilers: Principles, Techniques, and Tools (Dragon Book)",
                "author": "Alfred V. Aho, Monica S. Lam, Ravi Sethi, Jeffrey D. Ullman",
                "isbn": "978-0321486813",
                "category": "Computer Science",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "CS-R3-S1",
                "description": "Classic reference on lexical analysis, context-free grammars, LL/LR parsing, type checking, intermediate code generation, and optimization.",
                "table_of_contents": (
                    "Chapter 1: Introduction to Compiling\n"
                    "Chapter 2: A Simple Syntax-Directed Translator\n"
                    "Chapter 3: Lexical Analysis\n"
                    "Chapter 4: Syntax Analysis\n"
                    "Chapter 8: Code Generation"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "A compiler translates a program written in a high-level source language into an equivalent target program in machine code, "
                    "coordinating lexical scanning, parsing, semantic verification, and optimization passes."
                )
            },
            {
                "title": "Artificial Intelligence: A Modern Approach (4th Edition)",
                "author": "Stuart Russell, Peter Norvig",
                "isbn": "978-0134610993",
                "category": "Artificial Intelligence",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "AI-R1-S1",
                "description": "Leading textbook exploring intelligent agent architectures, search algorithms, probabilistic reasoning, machine learning, and deep neural models.",
                "table_of_contents": (
                    "Chapter 1: Introduction\n"
                    "Chapter 2: Intelligent Agents\n"
                    "Chapter 3: Solving Problems by Searching\n"
                    "Chapter 12: Quantifying Uncertainty\n"
                    "Chapter 19: Learning from Examples\n"
                    "Chapter 21: Deep Learning\n"
                    "Chapter 24: Natural Language Processing"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "Artificial intelligence seeks both to understand how intelligence works and to build rational agents capable of perceiving their "
                    "environment and taking actions that maximize expected performance.\n\n"
                    "---PAGE---\n"
                    "Page 2 — Chapter 2: Intelligent Agents\n\n"
                    "An agent is defined mathematically by the agent function mapping any percept sequence to an action, implemented concretely by an "
                    "agent program running on physical or virtual architecture."
                )
            },
            {
                "title": "Deep Learning",
                "author": "Ian Goodfellow, Yoshua Bengio, Aaron Courville",
                "isbn": "978-0262035613",
                "category": "Artificial Intelligence",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "AI-R1-S2",
                "description": "Mathematical foundation of modern neural networks covering linear algebra, backpropagation, CNNs, sequence modeling, and generative models.",
                "table_of_contents": (
                    "Chapter 1: Introduction\n"
                    "Part I: Applied Math and Machine Learning Basics (Chapters 2-5)\n"
                    "Part II: Deep Networks: Modern Practices (Chapters 6-12)\n"
                    "Part III: Deep Learning Research & Generative Models (Chapters 13-20)"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "Deep learning solves representation challenges by building complex concepts out of simpler hierarchies of nested features, "
                    "enabling computers to learn directly from raw pixels, audio, and text."
                )
            },
            {
                "title": "Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow",
                "author": "Aurelien Geron",
                "isbn": "978-1098125974",
                "category": "Artificial Intelligence",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "AI-R2-S1",
                "description": "Practical guide to end-to-end machine learning pipelines, regression, tree ensembles, neural networks, and transformers.",
                "table_of_contents": (
                    "Chapter 1: The Machine Learning Landscape\n"
                    "Chapter 2: End-to-End Machine Learning Project\n"
                    "Chapter 3: Classification\n"
                    "Chapter 7: Ensemble Learning and Random Forests\n"
                    "Chapter 10: Introduction to Artificial Neural Networks"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: The Machine Learning Landscape\n\n"
                    "Machine learning is the science of programming computers so they can learn patterns from data rather than relying solely on "
                    "explicitly hand-coded rules."
                )
            },
            {
                "title": "Designing Data-Intensive Applications",
                "author": "Martin Kleppmann",
                "isbn": "978-1449373320",
                "category": "Software Engineering",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "SE-R1-S2",
                "description": "Deep architectural guide to reliability, scalability, replication, partitioning, consensus, and distributed stream processing.",
                "table_of_contents": (
                    "Part I: Foundations of Data Systems\n"
                    "  Chapter 1: Reliable, Scalable, and Maintainable Applications\n"
                    "  Chapter 2: Data Models and Query Languages\n"
                    "Part II: Distributed Data (Replication, Partitioning, Consensus)\n"
                    "Part III: Derived Data (Batch & Stream Processing)"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Reliable, Scalable, and Maintainable Applications\n\n"
                    "Modern applications are data-intensive rather than compute-intensive: their hardest challenges revolve around volume, velocity, "
                    "fault tolerance, and evolving schemas over years of production operation."
                )
            },
            {
                "title": "Clean Code: A Handbook of Agile Software Craftsmanship",
                "author": "Robert C. Martin",
                "isbn": "978-0132350884",
                "category": "Software Engineering",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "SE-R1-S1",
                "description": "Essential software design paradigms covering clean syntax, SOLID principles, meaningful naming conventions, test-driven development, and refactoring.",
                "table_of_contents": (
                    "Chapter 1: Clean Code\n"
                    "Chapter 2: Meaningful Names\n"
                    "Chapter 3: Functions\n"
                    "Chapter 6: Objects and Data Structures\n"
                    "Chapter 9: Unit Tests\n"
                    "Chapter 17: Smells and Heuristics"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Clean Code\n\n"
                    "Even bad code can function—until messy abstractions slow every change to a crawl. Clean code reads like well-written prose, "
                    "expressing intent clearly through small, single-purpose functions."
                )
            },
            {
                "title": "The Pragmatic Programmer (20th Anniversary Edition)",
                "author": "David Thomas, Andrew Hunt",
                "isbn": "978-0135957059",
                "category": "Software Engineering",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "SE-R2-S1",
                "description": "Timeless engineering habits covering orthogonality, DRY principles, tracer bullets, automated testing, and pragmatic debugging.",
                "table_of_contents": (
                    "Chapter 1: A Pragmatic Philosophy\n"
                    "Chapter 2: A Pragmatic Approach (DRY, Orthogonality)\n"
                    "Chapter 4: Pragmatic Paranoia (Design by Contract, Assertions)\n"
                    "Chapter 7: While You Are Coding"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: A Pragmatic Philosophy\n\n"
                    "Take responsibility for your craft, think continuously about trade-offs, and never leave broken windows unrepaired in your codebase."
                )
            },
            {
                "title": "Design Patterns: Elements of Reusable Object-Oriented Software",
                "author": "Erich Gamma, Richard Helm, Ralph Johnson, John Vlissides",
                "isbn": "978-0201633610",
                "category": "Software Engineering",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "SE-R2-S2",
                "description": "The foundational Gang of Four catalog of creational, structural, and behavioral software design patterns.",
                "table_of_contents": (
                    "Chapter 1: Introduction\n"
                    "Chapter 3: Creational Patterns (Factory, Singleton, Builder)\n"
                    "Chapter 4: Structural Patterns (Adapter, Decorator, Proxy)\n"
                    "Chapter 5: Behavioral Patterns (Observer, Strategy, Command)"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "Design patterns name, abstract, and capture recurring object-oriented design solutions so teams share a common architectural vocabulary."
                )
            },
            {
                "title": "TCP/IP Illustrated, Volume 1: The Protocols (2nd Edition)",
                "author": "Kevin R. Fall, W. Richard Stevens",
                "isbn": "978-0321336316",
                "category": "Networking",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "NET-R1-S2",
                "description": "Packet-level walkthrough of ARP, IPv4/IPv6, ICMP, UDP, TCP congestion control, TLS, and DNS using real packet captures.",
                "table_of_contents": (
                    "Chapter 1: Introduction & Architecture\n"
                    "Chapter 4: ARP\n"
                    "Chapter 5: The Internet Protocol (IP)\n"
                    "Chapter 11: DNS\n"
                    "Chapter 12-16: TCP Connection, Flow Control, Congestion Control"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Introduction\n\n"
                    "Understanding protocols on the wire means examining exact packet headers, sequence numbers, and state transitions observed during live network exchanges."
                )
            },
            {
                "title": "High Performance Browser Networking",
                "author": "Ilya Grigorik",
                "isbn": "978-1449344764",
                "category": "Networking",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "NET-R2-S1",
                "description": "Practical insights into latency, TCP slow start, TLS handshakes, HTTP/2, HTTP/3, WebSockets, and WebRTC performance.",
                "table_of_contents": (
                    "Part I: Networking 101 (Latency, Bandwidth, TCP, UDP, TLS)\n"
                    "Part II: Performance of Wireless Networks\n"
                    "Part III: HTTP/1.1, HTTP/2 & Browser APIs"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Primer on Latency and Bandwidth\n\n"
                    "Speed on the modern web is governed far more by round-trip latency and handshake overhead than raw link bandwidth."
                )
            },
            {
                "title": "Discrete Mathematics and Its Applications (8th Edition)",
                "author": "Kenneth H. Rosen",
                "isbn": "978-1259676512",
                "category": "Mathematics",
                "total_copies": 5,
                "available_copies": 5,
                "shelf_location": "MTH-R1-S1",
                "description": "Essential mathematical foundations for computer science and cryptography: logic, proofs, sets, number theory, combinatorics, and graphs.",
                "table_of_contents": (
                    "Chapter 1: The Foundations: Logic and Proofs\n"
                    "Chapter 2: Basic Structures: Sets, Functions, Sequences\n"
                    "Chapter 4: Number Theory and Cryptography\n"
                    "Chapter 6: Counting\n"
                    "Chapter 10: Graphs"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Logic and Proofs\n\n"
                    "Propositional logic gives computer scientists exact rules of inference for reasoning about software correctness, circuit gates, and cryptographic proofs."
                )
            },
            {
                "title": "Linear Algebra Done Right (4th Edition)",
                "author": "Sheldon Axler",
                "isbn": "978-3031410253",
                "category": "Mathematics",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "MTH-R1-S2",
                "description": "Conceptual treatment of vector spaces, linear maps, eigenvalues, inner product spaces, and spectral theorems.",
                "table_of_contents": (
                    "Chapter 1: Vector Spaces\n"
                    "Chapter 2: Finite-Dimensional Vector Spaces\n"
                    "Chapter 3: Linear Maps\n"
                    "Chapter 5: Eigenvalues and Eigenvectors\n"
                    "Chapter 7: Operators on Inner Product Spaces"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Vector Spaces\n\n"
                    "Focusing directly on linear maps and invariant subspaces builds geometric intuition needed for machine learning, graphics, and quantum computing."
                )
            },
            {
                "title": "Introduction to Probability",
                "author": "Joseph K. Blitzstein, Jessica Hwang",
                "isbn": "978-1138369917",
                "category": "Mathematics",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "MTH-R2-S1",
                "description": "Intuitive narrative-driven coverage of conditioning, Bayes' rule, random variables, distributions, expectation, and Markov chains.",
                "table_of_contents": (
                    "Chapter 1: Probability and Counting\n"
                    "Chapter 2: Conditional Probability\n"
                    "Chapter 3: Random Variables and Their Distributions\n"
                    "Chapter 11: Markov Chains"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Probability and Counting\n\n"
                    "Probability provides the mathematical language for quantifying uncertainty—whether evaluating hash collisions, ML classifiers, or randomized algorithms."
                )
            },
            {
                "title": "Digital Design and Computer Architecture (RISC-V Edition)",
                "author": "Sarah L. Harris, David Harris",
                "isbn": "978-0128200643",
                "category": "Electronics",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "ECE-R1-S1",
                "description": "Bridges combinational and sequential digital logic gates straight into Verilog/SystemVerilog and RISC-V processor microarchitecture.",
                "table_of_contents": (
                    "Chapter 1: From Zero to One\n"
                    "Chapter 2: Combinational Logic Design\n"
                    "Chapter 3: Sequential Logic Design\n"
                    "Chapter 6: RISC-V Architecture\n"
                    "Chapter 7: Microarchitecture"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: From Zero to One\n\n"
                    "Complex microprocessors emerge from layers of abstraction built atop simple binary voltages and CMOS transistor switches."
                )
            },
            {
                "title": "The Art of Electronics (3rd Edition)",
                "author": "Paul Horowitz, Winfield Hill",
                "isbn": "978-0521809269",
                "category": "Electronics",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "ECE-R1-S2",
                "description": "Practical circuit design bible spanning analog electronics, op-amps, microcontrollers, power regulation, and signal integrity.",
                "table_of_contents": (
                    "Chapter 1: Foundations (Voltage, Current, Impedance)\n"
                    "Chapter 2: Bipolar Transistors\n"
                    "Chapter 4: Operational Amplifiers\n"
                    "Chapter 10: Digital Electronics"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Foundations\n\n"
                    "Practical circuit design balances analytical equations with component tolerances, impedance matching, and clean measurement intuition."
                )
            },
            {
                "title": "Computer Organization and Design (ARM / RISC-V)",
                "author": "David A. Patterson, John L. Hennessy",
                "isbn": "978-0128122754",
                "category": "Electronics",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "ECE-R2-S1",
                "description": "Standard hardware-software interface textbook exploring instruction sets, arithmetic ALUs, pipelining, and memory hierarchies.",
                "table_of_contents": (
                    "Chapter 1: Computer Abstractions and Technology\n"
                    "Chapter 2: Instructions: Language of the Computer\n"
                    "Chapter 4: The Processor\n"
                    "Chapter 5: Large and Fast: Exploiting Memory Hierarchy"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Computer Abstractions and Technology\n\n"
                    "Every line of software ultimately executes through instruction set architectures designed around performance, power efficiency, and pipelining."
                )
            },
            {
                "title": "Code: The Hidden Language of Computer Hardware and Software (2nd Edition)",
                "author": "Charles Petzold",
                "isbn": "978-0137909100",
                "category": "General",
                "total_copies": 4,
                "available_copies": 4,
                "shelf_location": "GEN-R1-S1",
                "description": "Accessible journey from Morse code and flashlights through relays, logic gates, binary adders, and modern operating systems.",
                "table_of_contents": (
                    "Chapter 1: Best Friends\n"
                    "Chapter 2: Codes and Combinations\n"
                    "Chapter 6: Logic with Switches\n"
                    "Chapter 12: A Binary Adding Machine\n"
                    "Chapter 20: The Central Processing Unit"
                ),
                "sample_excerpt": (
                    "Page 1 — Chapter 1: Best Friends\n\n"
                    "Long before silicon chips existed, humans solved the core problem of computing: encoding ideas into simple binary signals that travel across distance."
                )
            },
            {
                "title": "Countdown to Zero Day: Stuxnet and the Launch of the World's First Digital Weapon",
                "author": "Kim Zetter",
                "isbn": "978-0770436193",
                "category": "General",
                "total_copies": 3,
                "available_copies": 3,
                "shelf_location": "GEN-R1-S2",
                "description": "Investigative narrative chronicling the discovery, forensic reverse engineering, and geopolitical impact of the Stuxnet ICS cyberweapon.",
                "table_of_contents": (
                    "Prologue: A Code Like No Other\n"
                    "Part I: Discovery of the Worm\n"
                    "Part II: Four Zero-Days\n"
                    "Part III: Targeting Industrial Controllers"
                ),
                "sample_excerpt": (
                    "Page 1 — Prologue\n\n"
                    "When security researchers opened an ordinary-looking USB shortcut anomaly in June 2010, they uncovered the most sophisticated piece "
                    "of industrial cyber weaponry ever analyzed—capable of physically destroying centrifuges while replaying normal sensor telemetry."
                )
            }
        ]

        for b_data in books_data:
            existing_book = Book.query.filter_by(isbn=b_data["isbn"]).first()
            if not existing_book:
                book = Book(**b_data)
                db.session.add(book)
            else:
                # Enrich existing records with TOC & sample excerpt if missing
                if not existing_book.table_of_contents:
                    existing_book.table_of_contents = b_data["table_of_contents"]
                if not existing_book.sample_excerpt:
                    existing_book.sample_excerpt = b_data["sample_excerpt"]

        db.session.commit()
        print(f"[+] Synchronized {len(books_data)} books with Table of Contents & Chapter 1 excerpts.")

        # 4. Create sample initial loan and request for demo experience
        book1 = Book.query.filter_by(isbn="978-1119096726").first()
        book2 = Book.query.filter_by(isbn="978-0262046305").first()

        if book1 and not IssueRecord.query.filter_by(user_id=student_user.id, book_id=book1.id).first():
            today = date.today()
            loan = IssueRecord(
                user_id=student_user.id,
                book_id=book1.id,
                issue_date=today - timedelta(days=5),
                due_date=today + timedelta(days=9),
                status='issued',
                issued_by_id=admin_user.id
            )
            book1.available_copies = max(0, book1.available_copies - 1)
            db.session.add(loan)

        if book2 and not IssueRecord.query.filter_by(user_id=student_user.id, book_id=book2.id).first():
            req = IssueRecord(
                user_id=student_user.id,
                book_id=book2.id,
                status='pending'
            )
            db.session.add(req)

        # 5. Initial Security Audit Log
        if ActivityLog.query.count() == 0:
            log1 = ActivityLog(
                user_id=admin_user.id,
                username=admin_user.username,
                action='SYSTEM_INITIALIZED',
                ip_address='127.0.0.1',
                details='Database schema generated and 28-volume catalog initialized.'
            )
            db.session.add(log1)

        db.session.commit()


if __name__ == '__main__':
    seed_database()
