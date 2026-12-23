"""Pure, deterministic job match scoring."""

import re

from .extract import classify_job_skills, extract_domains, extract_skills


DIMENSIONS = (
    ("must_have_skills", "Must-have skills", 0.35),
    ("nice_to_have_skills", "Nice-to-have skills", 0.15),
    ("experience", "Experience and seniority", 0.20),
    ("domain", "Domain fit", 0.15),
    ("education", "Education and certifications", 0.15),
)


# Fixed reference year keeps scoring pure and deterministic; update deliberately.
REFERENCE_YEAR = 2026


def _years_required(text: str) -> int | None:
    values = [int(n) for n in re.findall(r"\b(\d{1,2})\s*\+?\s*(?:years|yrs)\b", text, re.I)]
    return max(values) if values else None


def _years_detected(text: str) -> int:
    ranges = [(int(a), int(b)) for a, b in re.findall(r"\b((?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{2})\b", text)]
    years = [max(0, end - start) for start, end in ranges if end >= start]
    # "2019 - present" style ranges: anchor to the fixed reference year so the
    # function stays pure and testable (see REFERENCE_YEAR).
    open_ranges = re.findall(r"\b((?:19|20)\d{2})\s*[-–]\s*(present|current|now|date)\b", text, re.I)
    years += [max(0, REFERENCE_YEAR - int(start)) for start, _ in open_ranges]
    # "11 years in product", "8+ years of experience", "12 yrs" all count.
    explicit = [int(n) for n in re.findall(r"\b(\d{1,2})\s*\+?\s*(?:years|yrs)\b", text, re.I)]
    graduation = [int(y) for y in re.findall(r"(?:graduated|graduation|class of)\s*(?:in\s*)?((?:19|20)\d{2})", text, re.I)]
    inferred = [max(0, REFERENCE_YEAR - y) for y in graduation if y <= REFERENCE_YEAR]
    return max(years + explicit + inferred, default=0)


def _ratio(found: set[str], needed: set[str]) -> int:
    return round(100 * len(found & needed) / len(needed)) if needed else 100


def _education(text: str) -> set[str]:
    found = set()
    patterns = {
        "degree": (r"\b(bachelor'?s?|master'?s?|phd|doctorate|degree|graduate|postgraduate|"
                   r"b\.?tech|m\.?tech|b\.?e\.?|m\.?e\.?|b\.?s\.?c?|m\.?s\.?c?|"
                   r"b\.?com|m\.?com|mba|b\.?des|m\.?des|b\.?a\.?|m\.?a\.?)\b"),
        "certification": r"\b(certification|certified|certificate|licence|license)\b",
    }
    for name, pattern in patterns.items():
        if re.search(pattern, text, re.I):
            found.add(name)
    return found


def score_match(resume_text: str, job_text: str) -> dict:
    must, nice = classify_job_skills(job_text)
    resume_skills = extract_skills(resume_text)
    matched = sorted((must | nice) & resume_skills)
    missing = sorted((must | nice) - resume_skills)
    required = _years_required(job_text)
    detected = _years_detected(resume_text)
    experience = 100 if required is None or required == 0 else min(100, round(100 * detected / required))
    jd_domains = extract_domains(job_text)
    resume_domains = extract_domains(resume_text)
    jd_education = _education(job_text)
    resume_education = _education(resume_text)
    scores = (_ratio(resume_skills, must), _ratio(resume_skills, nice), experience,
              _ratio(resume_domains, jd_domains), _ratio(resume_education, jd_education))
    dimensions = [{"key": key, "label": label, "score": value, "weight": weight}
                  for (key, label, weight), value in zip(DIMENSIONS, scores)]
    overall = round(sum(item["score"] * item["weight"] for item in dimensions))
    verdict = "strong" if overall >= 80 else "good" if overall >= 65 else "stretch" if overall >= 40 else "weak"
    missing_must = sorted(must - resume_skills)
    gaps = []
    suggestions = []
    if missing_must:
        gaps.append(f"{len(missing_must)} of {len(must)} must-have skills absent: {', '.join(missing_must)}")
        named = missing_must[:5]
        more = len(missing_must) - len(named)
        tail = f" and {more} more" if more > 0 else ""
        suggestions.append(f"Add specific evidence of {', '.join(named)}{tail} if you have used these skills.")
    missing_nice = sorted(nice - resume_skills)
    if missing_nice:
        gaps.append(f"Preferred skills not found: {', '.join(missing_nice)}")
        suggestions.append(f"Mention relevant {', '.join(missing_nice[:2])} work if you have it.")
    if required is not None and detected < required:
        gaps.append(f"{required} years requested; {detected} years detected in the resume")
        suggestions.append("Clarify your work dates and relevant experience in the resume.")
    missing_domains = sorted(jd_domains - resume_domains)
    if missing_domains:
        gaps.append(f"No evidence of {', '.join(missing_domains)} domain experience")
        suggestions.append(f"Highlight relevant {missing_domains[0]} work if you have it.")
    missing_education = sorted(jd_education - resume_education)
    if missing_education:
        gaps.append(f"Missing education evidence: {', '.join(missing_education)}")
        suggestions.append(f"List your relevant {missing_education[0]} if applicable.")
    if not suggestions:
        suggestions.append("Your resume covers the detected requirements. Keep the strongest evidence near the top.")
    return {"overall": overall, "verdict": verdict, "dimensions": dimensions, "matched": matched,
            "missing": missing, "years_required": required, "years_detected": detected,
            "top_gaps": gaps[:4], "suggestions": suggestions[:4]}
