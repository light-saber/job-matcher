from app.extract import extract_job_description, extract_skills, classify_job_skills


def test_skill_synonyms_and_word_boundaries():
    assert extract_skills("AB testing and SQL") == {"a/b testing", "sql"}
    assert extract_skills("split testing with SQLite") == {"a/b testing"}


def test_classify_required_and_preferred_skills():
    must, nice = classify_job_skills("Requirements\n- SQL required\n- Kubernetes\nPreferred\n- A/B testing\n")
    assert must == {"sql", "kubernetes"}
    assert nice == {"a/b testing"}


def test_classify_skills_on_heading_lines():
    must, nice = classify_job_skills("Requirements: SQL and Python\nPreferred: Kubernetes")
    assert must == {"sql", "python"}
    assert nice == {"kubernetes"}


def test_job_description_removes_navigation_and_scripts():
    html = "<nav>Home jobs</nav><script>secret()</script><main><h1>Data Analyst</h1><section><h2>Requirements</h2><p>SQL and Python experience needed to build dashboards for our payments team.</p></section></main>"
    result = extract_job_description(html)
    assert "Requirements" in result and "payments team" in result
    assert "Home jobs" not in result and "secret" not in result


def test_job_description_rejects_empty_page():
    assert extract_job_description("<html><nav>Sign in</nav><main>Sign in</main></html>") == ""


def test_must_have_line_with_inline_content_keeps_its_skills():
    must, nice = classify_job_skills("Must have SQL and data analysis skills")
    assert "sql" in must
    assert "data analysis" in must
    assert not nice


def test_bare_heading_line_contributes_nothing():
    must, nice = classify_job_skills("Requirements\nSQL")
    assert must == {"sql"}


def test_post_without_must_section_treats_skills_as_must_have():
    must, nice = classify_job_skills("We use Python and Kubernetes")
    assert "python" in must
    assert "kubernetes" in must


def test_preferred_heading_with_colon_is_nice_to_have():
    must, nice = classify_job_skills("Requirements\nSQL\nPreferred: Kubernetes")
    assert must == {"sql"}
    assert nice == {"kubernetes"}
