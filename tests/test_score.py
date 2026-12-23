from app.score import score_match


JD = """Requirements
- SQL required
- Python
- A/B testing
- 8+ years of experience in payments analytics
Preferred
- Kubernetes
- AWS certification
Education
- Bachelor's degree
"""


def test_score_is_deterministic_and_explainable():
    resume = "SQL, Python, split testing and payments analytics. Worked from 2014-2025. Bachelor's degree."
    first = score_match(resume, JD)
    assert first == score_match(resume, JD)
    assert sum(item["weight"] for item in first["dimensions"]) == 1
    assert len(first["dimensions"]) == 5
    assert first["years_required"] == 8
    assert first["years_detected"] == 11
    assert "a/b testing" in first["matched"]
    assert "kubernetes" in first["missing"]
    assert 0 <= first["overall"] <= 100


def test_missing_requirements_reduce_score_and_create_specific_advice():
    result = score_match("Retail associate with a bachelor's degree.", JD)
    assert "sql" in result["missing"]
    assert result["years_detected"] == 0
    assert result["dimensions"][0]["score"] == 0
    assert any("SQL" in item or "sql" in item for item in result["suggestions"])


def test_no_detected_year_requirement_is_neutral():
    result = score_match("Python and SQL", "Requirements\nPython and SQL")
    assert result["years_required"] is None
    assert result["dimensions"][2]["score"] == 100


def test_missing_preferred_skill_gets_specific_advice():
    result = score_match("SQL, Python, split testing, payments analytics. Worked from 2014-2025. Bachelor degree.", JD)
    assert "kubernetes" in result["missing"]
    assert any("kubernetes" in advice for advice in result["suggestions"])
