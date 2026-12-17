"""Deterministic matching. A keyword can support a skill, never a whole requirement."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from postings import RULE

ALIASES = {
    "JavaScript": r"javascript|(?<!\.)js",
    "TypeScript": "typescript",
    "Java": "java",
    "Python": "python",
    "SQL": "sql",
    "MongoDB": "mongodb",
    "Go": "golang|Go",
    "Ruby": "ruby",
    "Scala": "scala",
    "React": r"react(?:\.?js)?",
    "Node.js": r"node(?:\.?js)?",
    "Express.js": r"express(?:\.?js)?",
    "Next.js": r"next\.?js",
    "HTML": "html5?",
    "CSS": "css3?",
    "Tailwind": "tailwind(?: css)?",
    "REST APIs": r"rest(?:ful)?(?: apis?)?",
    "APIs": "apis?",
    "JWT": "jwt",
    "OAuth": "oauth",
    "Authentication": "authentication",
    "Git": "git",
    "GitHub": "github",
    "Docker": "docker",
    "AWS": "aws|amazon web services",
    "S3": "s3",
    "CI/CD": "ci/cd",
    "Vercel": "vercel",
    "RAG": "rag|retrieval[- ]augmented generation",
    "Vector search": "vector search",
    "LLMs": "llms?|large language models?",
    "AI": r"ai|artificial intelligence",
    "Code review": "code review(?:er|s)?",
    "Webhooks": "webhooks?",
    "Testing": "testing|tested",
    "Unit testing": "unit test[s]?|unit testing",
    "System design": "system design",
    "Algorithms": "algorithms?",
    "Data structures": "data structures",
    "Agile": "agile",
    "Microservices": "microservices?",
    "Performance": "performance optimization|core web vitals",
    "Full-stack": "full[ -]?stack",
    "Internship": "interns?|internships?",
    "MCA": "mca",
    "BCA": "bca",
    "Bachelor’s": "bachelor['’]?s?",
    "Master’s": "master['’]?s|master of",
    "C++": r"c\+\+",
    "C#": "c#",
    "PostgreSQL": "postgres(?:ql)?",
    "Kubernetes": "kubernetes|k8s",
    "Rust": "rust",
    "Linux": "linux",
    "Azure": "azure",
    "GCP": "gcp|google cloud",
    "Redis": "redis",
    "Kafka": "kafka",
    "GraphQL": "graphql",
    "MySQL": "mysql",
    "Spring Boot": "spring boot",
    "Django": "django",
    "FastAPI": "fastapi",
    "Angular": "angular",
    "Vue": r"vue(?:\.?js)?",
    "Bootstrap": "bootstrap",
    "Selenium": "selenium",
    "Playwright": "playwright",
    "Jest": "jest",
    "Integration testing": "integration test(?:s|ing)?",
    "Regression testing": "regression test(?:s|ing)?",
    "Test automation": "test automation|automated testing",
    "Accessibility": "accessibility|wcag",
    "Core Web Vitals": "core web vitals",
    "Lazy loading": "lazy loading",
    "Pull requests": "pull requests?",
    "GitHub API": "github api",
    "OpenRouter": "openrouter",
    "Embeddings": "embeddings?",
    "Gemini": "gemini",
    "LangChain": "langchain",
    "PyTorch": "pytorch",
    "TensorFlow": "tensorflow",
    "Machine learning": "machine learning",
    "SaaS": "saas",
    "Figma": "figma",
    "Jira": "jira",
}


def narrative_data():
    root = Path(__file__).resolve().parent
    folder = "private" if (root / "private" / "master.json").exists() else "sample"
    path = root / folder / "letters.json"
    data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    return data if isinstance(data, dict) else {}


def excluded(value):
    return any(
        phrase.casefold() in value.casefold()
        for phrase in STYLE.get("exclude", [])
        if phrase
    )


STYLE = narrative_data()


def lines(value):
    return [
        s.strip().lstrip("•- ")
        for s in value.splitlines()
        if s.strip() and not excluded(s)
    ]


def skills(master):
    return [
        t.strip()
        for t in re.split(r"[,\n;]", master["skills"])
        if t.strip() and not excluded(t)
    ]


def patterns(master):
    aliases = dict(ALIASES)
    for s in skills(master):
        if not any(re.fullmatch(p, s, re.IGNORECASE) for p in aliases.values()):
            aliases[s] = re.escape(s)
    return {
        s: re.compile(
            r"(?<![\w+#])(?:" + p + r")(?![\w+#])", 0 if s == "Go" else re.IGNORECASE
        )
        for s, p in aliases.items()
    }


@dataclass
class Entry:
    title: str
    stack: str
    bullets: list


def entries(text):
    for block in re.split(r"\n\s*\n", text.strip()):
        if excluded(block):
            continue
        parts = lines(block)
        if parts:
            title, *rest = parts
            stack = (
                rest.pop(0)[6:].strip()
                if rest and rest[0].lower().startswith("stack:")
                else ""
            )
            if (
                any(
                    name.casefold() in title.casefold()
                    for name in STYLE.get("inDevelopment", [])
                )
                and "in development" not in title.lower()
            ):
                title += " (in development)"
            yield Entry(title, stack, rest)


def comparison(job, master):
    sources = []
    for field in ("projects", "experience"):
        for e in entries(master[field]):
            for part in [*e.bullets, e.stack, e.title]:
                if part:
                    sources.append((e.title, part))
    sources += [("Education", v) for v in lines(master["education"])]
    sources += [("Skills", v) for v in skills(master)]
    sources += [("Summary", v) for v in lines(master["summary"])]
    pats = patterns(master)
    evidence, confirm = {}, []
    requirements = [("Required", s) for s in job["required"]] + [
        ("Preferred", s) for s in job["preferred"]
    ]
    if not requirements:
        requirements = [
            ("Check context", s)
            for s in job["jd"].splitlines()
            if any(p.search(s) for p in pats.values())
        ]
    for level, line in [*requirements, ("Role", job["role"])]:
        found, unknown = [], []
        remaining = line
        for term in sorted(pats, key=len, reverse=True):
            pat = pats[term]
            if not pat.search(remaining):
                continue
            remaining = pat.sub(" ", remaining)
            hit = next(((group, v) for group, v in sources if pat.search(v)), None)
            if hit:
                found.append(term)
                evidence.setdefault(hit, set()).add(term)
            else:
                unknown.append(term)
        unverified = re.sub(
            r"\b(?:and|or|with)\b|[\s,./&()+-]", "", remaining, flags=re.IGNORECASE
        )
        if level != "Role" and (
            unknown
            or not found
            or RULE.search(line)
            or unverified
            or level == "Check context"
        ):
            confirm.append({"level": level, "text": line, "missing": unknown})
    return {
        "matches": [
            {"source": key[0], "proof": key[1], "terms": sorted(tags)}
            for key, tags in evidence.items()
        ],
        "confirm": confirm,
    }


# A title takes precedence over incidental terms in company descriptions.
FAMILIES = {
    "qa": r"QA|quality assurance|SDET|test engineer|test automation",
    "tools": r"developer (?:tools?|experience|productivity)|devtools|code review(?:er)?s?",
    "full": r"full[ -]?stack|MERN",
    "front": r"front[ -]?end|UI developer|web designer",
    "backend": r"back[ -]?end|API developer|server[ -]?side",
    "ai": r"AI|LLMs?|RAG|ML|machine learning|generative|NLP",
}
FOUNDATIONS = {
    "full": "JavaScript,React.js,Next.js,HTML5,CSS3,Node.js,Express.js,REST APIs,MongoDB,JWT Authentication,SQL,Git,Unit Testing,AWS S3",
    "front": "JavaScript,React.js,Next.js,HTML5,CSS3,Tailwind CSS,Responsive Design,Performance Optimization,Three.js,REST APIs,Git,Unit Testing",
    "backend": "Node.js,Express.js,REST APIs,JWT Authentication,OAuth 2.0,JavaScript,Java,SQL,MongoDB,AWS S3,Docker,Git,Unit Testing,CI/CD",
    "tools": "JavaScript,Python,Git,GitHub,Next.js,Node.js,REST APIs,OAuth 2.0,LLM API Integration (OpenRouter),RAG,MongoDB Atlas Vector Search,CI/CD,Unit Testing",
    "ai": "Python,JavaScript,SQL,RAG,MongoDB Atlas Vector Search,LLM API Integration (OpenRouter),Generative AI,Prompt Engineering,Agentic Workflows,Next.js,REST APIs,Git",
    "qa": "Unit Testing,SDLC,Agile/Scrum,Performance Optimization,Python,Java,JavaScript,SQL,Git,CI/CD,REST APIs,Docker",
    "general": "Java,JavaScript,Python,SQL,Data Structures & Algorithms,System Design,Unit Testing,Git,React.js,Node.js,REST APIs,MongoDB,GitHub,CI/CD",
}
CATEGORIES = {
    "Languages": r"JavaScript|TypeScript|Java|Python|SQL|Ruby|Go|Rust|C\+\+|C#|Scala",
    "Web": r"React|Next\.js|HTML|CSS|Tailwind|Three\.js|Responsive Design|Bootstrap|SCSS|Angular|Vue",
    "Backend": r"Node\.js|Express|REST|JWT|OAuth|Microservices|Spring|Django|FastAPI|GraphQL",
    "Data & AI": r"MongoDB|Generative|LLM|Prompt|RAG|Agentic|PostgreSQL|Redis|MySQL|Vector",
    "Tools": r"Git|Docker|AWS|Vercel|CI/CD|Jenkins|Kubernetes|Azure|GCP",
}


def focus(job):
    if job.get("focus") in FOUNDATIONS:
        return job["focus"]

    def detect(text):
        return next(
            (
                kind
                for kind, p in FAMILIES.items()
                if re.search(r"\b(?:" + p + r")\b", text, re.IGNORECASE)
            ),
            None,
        )

    explicit = detect(job["role"])
    if explicit == "tools" and re.search(
        r"\b(?:AI|LLM|ML)\b", job["role"], re.IGNORECASE
    ):
        return "ai"
    if explicit:
        return explicit
    primary = "\n".join(job["required"]) or job["jd"][:2500]
    if re.search(
        r"\b(LLMs?|RAG|generative AI|vector search)\b", primary, re.IGNORECASE
    ):
        return "ai"
    if re.search(
        r"\b(developer tools?|webhooks?|pull requests?)\b", primary, re.IGNORECASE
    ):
        return "tools"
    ui = bool(
        re.search(r"\b(React|CSS|HTML|Angular|Vue|frontend)\b", primary, re.IGNORECASE)
    )
    server = bool(
        re.search(
            r"\b(Node\.?js|RESTful|APIs?|backend|Express\.js)\b", primary, re.IGNORECASE
        )
    )
    if ui and server:
        return "full"
    if ui:
        return "front"
    if server:
        return "backend"
    # An expectation to use AI tools is common in general engineering roles.
    return (
        detect(re.sub(r"\bAI tools?\b", "", primary, flags=re.IGNORECASE)) or "general"
    )


def option(entry, bullet, data):
    # Never reuse a passage once its source statement is changed or moved to an unrelated job.
    return next(
        (
            s
            for s in data.get("options", [])
            if s["entry"].casefold() in entry.title.casefold() and s["fact"] == bullet
        ),
        {},
    )


def weights(job, master):
    fields = [
        (job["role"], 9),
        ("\n".join(job["required"]), 6),
        ("\n".join(job["preferred"]), 3),
        (job["jd"], 1),
    ]
    return [
        (p, max(w for text, w in fields if p.search(text)))
        for p in patterns(master).values()
        if any(p.search(text) for text, w in fields)
    ]


def select(job, master):
    kind = focus(job)
    preferred = STYLE.get("preference", {}).get(kind, [])
    data = STYLE
    terms = weights(job, master)

    def rank(text):
        return sum(w for p, w in terms if p.search(text))

    def choose(field):
        result = list(entries(master[field]))
        for e in result:

            def merit(bullet, e=e):
                item = option(e, bullet, data)
                return (
                    rank(bullet) + 6 * (kind in item.get("focus", [])),
                    bool(re.search(r"\d[%+]", bullet)),
                )

            e.bullets.sort(key=merit, reverse=True)

        def score(e):
            idx = next(
                (i for i, label in enumerate(preferred) if label in e.title.lower()),
                None,
            )
            # Keep the specified lead project. Other entries compete on the work they describe.
            score = rank(" ".join([e.title, e.stack, *e.bullets]))
            return (idx == 0, score + (3 - idx if idx is not None else 0))

        return sorted(result, key=score, reverse=True)[:2]

    base = FOUNDATIONS[kind].lower().split(",")

    def priority(skill):
        key = skill.lower()
        affinity = len(base) - base.index(key) if key in base else 0
        direct = any(p.fullmatch(skill) for p, w in terms)
        return (rank(skill), direct, affinity)

    unique = {s.lower(): s for s in reversed(skills(master))}
    candidates = [
        s
        for s in reversed(list(unique.values()))
        if s.lower() in base or any(p.fullmatch(s) for p, w in terms)
    ]
    for pattern, weight in terms:
        if weight >= 3 and not any(pattern.search(s) for s in candidates):
            supporting = [s for s in unique.values() if pattern.search(s)]
            if supporting:
                candidates.append(min(supporting, key=len))
    ranked = sorted(candidates or skills(master), key=priority, reverse=True)
    return ranked[:16], choose("projects"), choose("experience")


def skill_lines(ordered):
    groups = {}
    for s in ordered:
        category = next(
            (c for c, p in CATEGORIES.items() if re.match(p, s, re.IGNORECASE)),
            "Practices",
        )
        if category == "Data & AI" and re.fullmatch(
            r"MongoDB|PostgreSQL|Redis|MySQL|SQL", s, re.IGNORECASE
        ):
            category = "Databases"
        groups.setdefault(category, []).append(s)
    for first, second, label in [
        ("Backend", "Databases", "Backend & databases"),
        ("Tools", "Practices", "Tools & practices"),
        ("Languages", "Web", "Languages & web"),
    ]:
        if (
            first in groups
            and second in groups
            and min(len(groups[first]), len(groups[second])) <= 1
        ):
            if len(label) + len(", ".join(groups[first] + groups[second])) > 90:
                continue
            merged = groups[first] + groups[second]
            groups = {
                label if k == first else k: merged if k == first else v
                for k, v in groups.items()
                if k != second
            }
    return [label + ": " + ", ".join(items) for label, items in groups.items()]


def resume(job, master):
    ordered, projects, work = select(job, master)
    kind = focus(job)
    data = STYLE
    out = [
        master["name"],
        *lines(master["contact"]),
        f"Target role: {job['role']} | {job['company']}",
    ]
    summary = lines(master["summary"])
    if summary and master["summary"].strip() == data.get("originalSummary"):
        group = work if kind in ("qa", "front") else projects
        if group:
            e = group[0]
            for fact in e.bullets:
                editorial = option(e, fact, data)
                if editorial.get("summary") and kind in editorial["focus"]:
                    summary = [editorial["summary"]]
                    stack = {s.strip() for s in e.stack.split(",")}
                    if editorial.get("summaryWithStack") and set(
                        editorial["summaryStack"]
                    ).issubset(stack):
                        summary = [editorial["summaryWithStack"]]
                    break
    if summary:
        out.extend(["## Summary", *summary])
    if ordered:
        out.extend(["## Technical Skills", *skill_lines(ordered)])
    sections = [("Projects", projects), ("Experience", work)]
    if kind in ("front", "qa"):
        sections.reverse()
    relevant = weights(job, master)
    for heading, group in sections:
        if not group:
            continue
        out.append("## " + heading)
        for i, e in enumerate(group):
            out.append("** " + e.title)
            if e.stack:
                out.append(e.stack)
            count = (
                (4 if i == 0 and kind in ("ai", "tools", "general") else 3)
                if heading == "Projects"
                else (3 if kind == "front" and i == 0 else 2)
            )
            for bullet in e.bullets[:count]:
                rewrite = option(e, bullet, data).get("bullet", bullet)
                # Keep a source term when a shorter paraphrase would lose it.
                if any(p.search(bullet) and not p.search(rewrite) for p, w in relevant):
                    rewrite = bullet
                out.append("- " + rewrite)
    if lines(master["education"]):
        out.append("## Education")
        for edu in lines(master["education"])[:2]:
            degree, sep, details = edu.partition(" | ")
            out.append("** " + degree)
            if sep:
                out.append(details)
    return "\n".join(out)


# These are interests and questions. Applicant claims come only from the profile.
OPENINGS = [
    (
        "financial infrastructure|payments? processing|payment systems?",
        "A small change to a payment flow can affect a business in the middle of a sale. That’s what interests me about engineering at {company}. I want to learn how your engineers review a change, test its assumptions and decide when it’s safe to release.",
    ),
    (
        "file sharing|file-sharing|file storage|document sharing",
        "What drew me to {company} was the work on file sharing. A recipient expects a link to open immediately, while the owner expects to control who can use it. I enjoy working out how to meet both expectations in the same product.",
    ),
    (
        "retrieval.augmented|vector search|RAG",
        "What interests me about retrieval is the difference between finding related text and finding the evidence a person needs. I want to work on how a system chooses that evidence and how a user can check the answer.",
    ),
    (
        "webhooks?|developer tools?|pull requests?|code reviews?",
        "I want to build tools that help developers decide what to do next. A review comment is useful when it shows why a change matters and gives the author enough context to check it.",
    ),
    (
        "web vitals|page (?:speed|load)|front.end performance|web performance",
        "I’m drawn to the performance work at {company} because a page that looks fast on a developer’s machine can still leave someone on a phone waiting. I’d like to work on how the team finds and closes that gap.",
    ),
    (
        "identity|permissions?|authentication|access control|authori[sz]ation|OAuth",
        "Access control interests me because a successful sign-in is only the start of a request. I want to work on how a service decides which actions to allow and how it explains a refusal to the user.",
    ),
    (
        "test automation|regression testing|automated test[s]?",
        "I’m interested in how a team turns a bug report into a test that will catch the same problem in a later release. That connection between investigation and prevention is what draws me to this role.",
    ),
    (
        "data pipelines?|data ingestion|event processing",
        "I’m interested in the point where incoming data becomes something another service can rely on. I’d like to work on how a team detects missing or duplicate events and recovers from them.",
    ),
    (
        "accessibility|accessible interfaces|inclusive design",
        "I’m interested in what happens when someone uses an interface with a keyboard or on a small screen. I want to work on components that keep the next action clear across those different ways of navigating.",
    ),
]
INTERESTS = {
    "ai": "I’m interested in how people check an AI system’s answer. I want to work on tools that make the source of a suggestion easy to inspect, especially when the context is incomplete.",
    "tools": "I’d like to build tools that give developers useful feedback while a change is still fresh in their minds. Choosing what to show and when to show it is the part of that work I find most interesting.",
    "full": "I’m interested in owning a feature from the interaction in the browser through the API that handles it. I especially like working out what the interface should show when a request takes longer than expected or fails.",
    "backend": "I’m interested in the decisions behind a reliable API. What should a client be able to retry safely, and how can the service explain why a request failed?",
    "front": "I’m interested in making a page usable from the moment it opens. The work I’d like to do combines responsive layout with careful choices about what the browser loads first.",
    "qa": "I like taking a failure that someone has seen once and finding a way for a second person to reproduce it. I’d like to work closely with developers on turning those findings into regression tests.",
    "general": "I’m interested in taking a feature through implementation and review, then checking how it behaves for the people using it. I’d like to work on a team where I can follow a change through all three steps.",
}
QUESTIONS = {
    "backend": "how your team tests API behavior at the boundaries of normal use",
    "front": "how your team decides which parts of a user journey to improve first",
    "full": "how your team turns feedback from users into changes across the interface and API",
    "qa": "how your team chooses which failure cases to cover before a release",
    "ai": "how your team evaluates the usefulness of model outputs",
    "tools": "how your team measures whether a tool saves developers time during review",
    "general": "how new engineers on your team take a change from a first review to production",
}


def motivation(job, kind):
    personal = job.get("motivation", "").strip()
    if personal:
        return " ".join(personal.split())
    for pattern, text in OPENINGS:
        if re.search(r"\b(?:" + pattern + r")\b", job["jd"], re.IGNORECASE):
            return text.format(company=job["company"])
    return INTERESTS[kind]


def fallback_story(entry, fact):
    ident = entry.title.split(" — ")[0]
    if (
        "in development" in entry.title.lower()
        and "in development" not in ident.lower()
    ):
        ident += " (in development)"
    if " | " in ident:
        ident = ident.rsplit(" | ", 1)[-1]
    if re.match(
        r"^(?:Built|Used|Designed|Tested|Implemented|Developed|Delivered|Created|Integrated|Improved|Added|Led|Automated|Wrote|Reduced|Maintained|Optimized|Managed|Collaborated|Shipped|Deployed|Secured|Worked)\b",
        fact,
    ):
        return f"On {ident}, I {fact[0].lower() + fact[1:]}"
    return f"My work on {ident} is one example. {fact}"


def examples(job, master):
    _, projects, work = select(job, master)
    kind = focus(job)
    data = STYLE
    terms = weights(job, master)
    candidates = []
    for e in projects + work:
        if not e.bullets:
            continue

        def score(b, e=e):
            story = option(e, b, data)
            emphasis = kind in story.get("focus", [])
            affinity = sum(w for p, w in terms if p.search(b))
            return affinity + 14 * emphasis + 8 * bool(story.get("text"))

        fact = max(e.bullets, key=score)
        story = option(e, fact, data).get("text") or fallback_story(e, fact)
        order = next(
            (
                i
                for i, part in enumerate(STYLE.get("preference", {}).get(kind, []))
                if part in e.title.lower()
            ),
            None,
        )
        boost = {0: 100, 1: 11, 2: 2}.get(order, 0)
        candidates.append((boost + score(fact), story))
    return [
        story
        for _, story in sorted(candidates, key=lambda item: item[0], reverse=True)[:2]
    ]


def letter(job, master):
    kind = focus(job)
    role, company = job["role"], job["company"]
    body = [
        master["name"],
        *lines(master["contact"]),
        "",
        f"Re: {role} | {company}",
        "",
        f"Dear {company} hiring team,",
        "",
        motivation(job, kind),
        "",
    ]
    for story in examples(job, master):
        body.extend([story, ""])
    question = QUESTIONS[kind]
    body.extend(
        [
            f"I’d welcome the chance to discuss {question}. Thank you for considering my application.",
            "",
            "Sincerely,",
            master["name"],
        ]
    )
    return "\n".join(body)
