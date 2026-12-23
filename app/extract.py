"""Deterministic extraction shared by the scorer and the fetcher."""

import re


SKILLS = {
    "sql": ("sql",), "python": ("python",), "kubernetes": ("kubernetes", "k8s"),
    "a/b testing": ("a/b testing", "ab testing", "split testing", "a-b testing"),
    "stakeholder management": ("stakeholder management", "managing stakeholders"),
    "pricing analytics": ("pricing analytics", "price analytics"),
    "aws": ("aws", "amazon web services"), "excel": ("excel",),
    "tableau": ("tableau",), "power bi": ("power bi", "powerbi"),
    "machine learning": ("machine learning", "ml"), "data analysis": ("data analysis", "data analytics", "analytics"),
    "project management": ("project management",), "javascript": ("javascript",),
    "react": ("react",), "docker": ("docker",), "git": ("git",),
    "api design": ("api design", "rest api", "restful api"),
    "product strategy": ("product strategy", "product vision"),
    "roadmapping": ("roadmap", "roadmapping", "road map"),
    "experimentation": ("experimentation", "experiments", "experiment design"),
    "genai": ("genai", "generative ai", "llm", "large language model"),
    "forecasting": ("forecasting", "demand forecasting"),
    "segmentation": ("segmentation",),
    "google analytics": ("google analytics", "ga4"),
    "sql analytics": ("data insights", "insights"),
}

DOMAINS = {
    "payments": ("payments", "payment", "fintech", "banking"),
    "retail": ("retail", "ecommerce", "e-commerce"),
    "gaming": ("gaming", "games", "game development"),
    "healthtech": ("healthtech", "healthcare", "medical"),
    "data": ("data", "analytics", "business intelligence"),
    "infra": ("infrastructure", "infra", "devops", "cloud"),
    "ai/ml": ("artificial intelligence", "machine learning", "ai", "ml"),
    "ads": ("advertising", "ads", "adtech"),
    "growth": ("growth", "acquisition", "retention"),
}


def _contains(text: str, term: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.I))


def extract_skills(text: str) -> set[str]:
    return {name for name, synonyms in SKILLS.items() if any(_contains(text, word) for word in synonyms)}


def extract_domains(text: str) -> set[str]:
    return {name for name, synonyms in DOMAINS.items() if any(_contains(text, word) for word in synonyms)}


MUST_HEADING = re.compile(
    r"^(?:requirements?|must[\s-]?have|you have|qualifications?|what you'?ll need|about you)\b[:\-]?\s*",
    re.I)
NICE_HEADING = re.compile(
    r"^(?:preferred|nice[\s-]to[\s-]have|bonus(?: points)?|good to have|a plus)\b[:\-]?\s*",
    re.I)


def classify_job_skills(text: str) -> tuple[set[str], set[str]]:
    """Split a job description into must-have and nice-to-have skills.

    Heading lines are stripped of their heading text rather than dropped, so
    "Must have SQL and data analysis" contributes SQL. If the posting never
    states must-haves explicitly, every skill it mentions counts as must-have
    instead of leaving the dimension vacuously at 100%.
    """
    must: set[str] = set()
    nice: set[str] = set()
    section = "must"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        lower = stripped.lower()

        heading = MUST_HEADING.match(stripped)
        if heading:
            section = "must"
            stripped = stripped[heading.end():].strip()
        else:
            heading = NICE_HEADING.match(stripped)
            if heading:
                section = "nice"
                stripped = stripped[heading.end():].strip()

        if not stripped:
            continue

        target = nice if section == "nice" or re.search(r"\b(preferred|bonus|plus)\b", lower) else must
        target.update(extract_skills(stripped))

    if not must:
        must = extract_skills(text)
    return must, nice - must


def extract_job_description(html: str) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()
    candidates = [soup.select_one(selector) for selector in (
        "[class*='description']", "[id*='description']", "[class*='job-content']", "article", "main", "body"
    )]
    for node in candidates:
        if node is None:
            continue
        text = "\n".join(part.strip() for part in node.stripped_strings if part.strip())
        if len(text) >= 80 and len(text.split()) >= 12:
            return text[:50000]
    return ""
