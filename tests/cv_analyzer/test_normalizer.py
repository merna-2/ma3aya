import pytest

from cv_analyzer.normalizer import SkillNormalizer
from cv_analyzer.taxonomy import Taxonomy


@pytest.fixture(scope="module")
def normalizer():
    return SkillNormalizer(Taxonomy.load())


def codes(normalizer, text, list_context=False):
    return [m.skill_code for m in normalizer.find(text, list_context)]


def test_taxonomy_loads_without_conflicts():
    taxonomy = Taxonomy.load()
    assert len(taxonomy.skills) == 56
    assert taxonomy.conflicts == []


@pytest.mark.parametrize("term, code", [
    ("React.js", "react"), ("ReactJS", "react"), ("React", "react"),        # master spec §4.2 example
    ("Node.js", "nodejs_express"), ("PostgreSQL", "sql"), ("K8s", "kubernetes"),
    ("Unit Testing", "unit_testing"), ("Kubernetes", "kubernetes"),         # official names, not in aliases
    ("ORM", "orm"),                                                         # name without "(SQLAlchemy / Prisma)"
])
def test_resolve_known_terms(normalizer, term, code):
    assert normalizer.resolve(term) == code


def test_unknown_terms_are_not_guessed(normalizer):
    for term in ["Java", "C++", "Angular", "Spring Boot", "Reactor"]:
        assert normalizer.resolve(term) is None


def test_whole_term_only(normalizer):
    assert codes(normalizer, "parsed json files with jsonschema", True) == []      # no "js" inside "json"
    assert codes(normalizer, "HTML and CSS") == ["html_css", "html_css"]       # "ml" not inside "html"


def test_longest_term_wins(normalizer):
    assert codes(normalizer, "GitHub Actions") == ["ci_cd"]                    # not git
    assert codes(normalizer, "React Native app") == ["react_native"]           # not react
    assert codes(normalizer, "Docker Compose") == ["docker"]
    assert codes(normalizer, "Node.js") == ["nodejs_express"]


def test_hyphen_space_and_plural_variants(normalizer):
    assert codes(normalizer, "offline-first storage") == ["local_storage_offline"]
    assert codes(normalizer, "0.89 ROC-AUC") == ["model_evaluation"]
    assert codes(normalizer, "Large Language Models (LLMs)") == ["nlp_basics"]
    assert codes(normalizer, "ASP.NET Core Web API") == ["rest_api"]
    assert codes(normalizer, "JavaScript (ES6+)") == ["javascript", "javascript"]


def test_ambiguous_terms_only_count_in_lists(normalizer):
    sentence = "Took a rest, then added caching and a provider for navigation"
    assert codes(normalizer, sentence) == []
    assert codes(normalizer, "REST", list_context=True) == ["rest_api"]
    # bare "provider" left the aliases in taxonomy_updated_2 (Aya); the package name still counts
    assert codes(normalizer, "Flutter Provider", list_context=True) == ["mobile_state_nav"]
    assert codes(normalizer, "Caching", list_context=True) == ["redis_caching"]


@pytest.mark.parametrize("text, list_context, expected", [
    ("Deployed services with Helm Charts on Kubernetes", True, ["kubernetes"]),   # not data_viz
    ("Worked with the rest of the team on REST APIs", False, ["rest_api"]),        # only the real REST
    ("Used GitHub Copilot daily, versioned with Git", False, ["git"]),             # copilot is not git
    ("Handled node management in K8s, built APIs in Node.js", False, ["kubernetes", "nodejs_express"]),
    ("Picked a cloud provider: AWS", True, ["cloud_basics"]),                       # not mobile_state_nav
])
def test_aya_ignore_phrases_never_match(normalizer, text, list_context, expected):
    assert codes(normalizer, text, list_context) == expected


def test_taxonomy_v3_aliases():
    """taxonomy_updated_2 (Aya, 2026-12-16): the bare "charts"/"provider" aliases are gone."""
    taxonomy = Taxonomy.load()
    assert taxonomy.ignore_phrases and "helm charts" in taxonomy.ignore_phrases
    assert taxonomy.terms.get("flutter provider") == "mobile_state_nav"
    assert taxonomy.terms.get("node js") == "nodejs_express"
    assert "charts" not in taxonomy.terms and "provider" not in taxonomy.terms


# ------------------------------------------------------------------ list_only from Aya's data (A7, D24)

def test_list_only_comes_from_the_data():
    taxonomy = Taxonomy.load()
    assert taxonomy.list_only is not None and len(taxonomy.list_only) == 54     # taxonomy 2026-12-23 (aliases v3)
    assert {"rest", "statistics", "algorithms", "ml", "rag"} <= taxonomy.list_only


def test_data_list_only_replaces_the_code_list(normalizer):
    # "statistics" is list_only in Aya's file: a sentence does not count it, a skill list does
    assert codes(normalizer, "I enjoy statistics a lot") == []
    assert codes(normalizer, "Statistics", list_context=True) == ["statistics"]
    # "feature extraction" was only in the old code list; Aya kept it 0, so it counts in a sentence
    assert "feature extraction" not in normalizer.taxonomy.list_only
