# VCR Cassette E2E Testing Pattern

**Date:** 2026-07-09
**Session:** W4-CB1 (T25) — Tests E2E con VCR.py
**Task:** `t_4a16dec9`
**Cost:** ~10 créditos Tavily para grabación inicial (~$0.10)
**Commit:** `92b4e57`

## When to use

The app under test calls an external API (Tavily, OpenAI, Gemini) during critical paths. You want:

1. A single real recording session to capture responses
2. CI to replay the recorded responses without touching the real API
3. Pipeline coverage: planning → harvesting → synthesis → quality scoring

## The two-phase pattern

### Phase A — Record (one-time, consumes credits)

```python
# tests/test_e2e_deep_research.py
import vcr

@vcr.use_cassette(
    "tests/cassettes/test_e2e_basic_research_pipeline.yaml",
    record_mode="once",                    # only records if cassette missing
    filter_headers=["authorization"],      # STRIP API keys from cassette!
    decode_compressed_response=True,
)
async def test_e2e_basic_research_pipeline():
    # Run the full pipeline against real APIs
    result = await service.run_investigation_flow(
        topic="AI impact on job market",
        depth=1,  # basic — minimiza créditos
        ...
    )
    # Assert pipeline output exists
    assert result.synthesis is not None
```

**Rules for Phase A:**
- Record ONLY 1 project at `basic` depth (∼10 queries = ~10 créditos)
- NEVER record `super_sayayin` (30+ queries = waste)
- `filter_headers=["authorization"]` — mandatory: strips API keys from the YAML
- Mock non-target APIs (Gemini/DeepSeek) to avoid cascading costs

### Phase B — Replay (CI, zero cost)

```bash
pytest tests/test_e2e_deep_research.py -v --vcr-record=none
```

The cassette contains the full HTTP request/response pairs. `--vcr-record=none` means VCR raises `CannotOverwriteExistingCassetteException` if the test tries a real HTTP call not in the cassette — this is the safety net.

## Cassette anatomy

A VCR cassette is a YAML file (~688KB for 2 POST interactions):

```yaml
interactions:
- request:
    method: POST
    uri: https://api.tavily.com/search
    body: '{"query": "AI job market automation trends", ...}'
    headers: {}
  response:
    status:
      code: 200
    body:
      string: '{"results": [...], "response_time": 1.23}'
```

**Security:** The `filter_headers=["authorization"]` directive replaces the real `Authorization` header with `[REDACTED]` in the cassette. Verify after recording:

```bash
grep -i 'api_key\|authorization\|bearer\|x-api-key' tests/cassettes/*.yaml
# → 0 matches, or only [REDACTED]
```

If a cassette exposes an API key:
1. Delete the cassette
2. Rotate the API key
3. Re-record with `filter_headers` fixed

## Test structure (verified pattern)

```
tests/
├── cassettes/
│   └── TestE2EDeepResearchPipeline.test_e2e_basic_research_pipeline.yaml  ← VCR recording
├── test_e2e_deep_research.py             ← 4 tests total (1 E2E + 3 integrity)
└── ...                                    ← existing unit tests
```

**4-test suite layout:**
1. `test_e2e_basic_research_pipeline` — full pipeline (VCR-recorded)
2. `test_cassette_exists` — verify cassette file on disk
3. `test_cassette_contains_tavily_response` — verify cassette has real HTTP 200s
4. `test_cassette_no_api_keys` — grep cassette for leaked credentials

## CI configuration

```yaml
# pytest.ini or pyproject.toml
[tool.pytest.ini_options]
addopts = "--vcr-record=none"
```

Or pass per-run:

```bash
python3 -m pytest tests/ --vcr-record=none
```

If a VCR test fails in CI with `CassetteNotFoundException`, the cassette wasn't committed — ensure `tests/cassettes/` is checked into git.

## Full suite regression check

After adding VCR tests, run the entire test suite to catch regressions:

```bash
python3 -m pytest tests/ -v --tb=short --vcr-record=none
# Expected: NNN passed (including pre-existing tests and new VCR tests)
```

In Sprint 3, the suite grew from 307 to 323 tests with zero regressions.

## Pitfalls

**Cassette staleness.** If the API response schema changes (e.g., Tavily adds a new field), the cassette will still replay the old response. The tests pass against stale data. **Mitigation:** Re-record cassettes periodically (monthly) or whenever an API integration bug surfaces.

**Cassette size creep.** A single `basic` project produces ~688KB of cassette. Multiple tests or `super_sayayin` depth could balloon to several MB. **Mitigation:** Keep cassettes in git LFS or set a `.gitattributes` marker.

**Skipping `filter_headers`.** This is the most common mistake. Without it, the cassette contains raw API keys committed to the repo. **Always** add `filter_headers=["authorization"]` (or the specific header your API uses).

**Mock non-VCR APIs.** If the pipeline also calls Gemini/DeepSeek/Redis, VCR won't intercept those unless you wrap them too. Mock them explicitly:

```python
@pytest.fixture(autouse=True)
def mock_non_tavily_apis():
    with patch("google.generativeai.GenerativeModel.generate_content") as mock_gemini, \
         patch("your_module.redis_client.ping") as mock_redis:
        mock_gemini.return_value.text = json.dumps({"queries": ["mock query"]})
        mock_redis.return_value = True
        yield
```

**`vcrpy` may not be installed.** Add to `requirements.txt`:

```
vcrpy>=6.0.0
pytest-vcr>=1.0.0
```
