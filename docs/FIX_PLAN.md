# SakanMatch Code Quality Fix Plan

Based on analysis of `muslim098-sakk1-analysis-report.json` (737 antipatterns reported).

After filtering out **~650 false positives** (Django import scanner issues, auto-generated
migration files, standard Django class patterns), approximately **80 real issues** remain,
organized into 6 phases below.

---

## Execution Strategy

- Execute **2 phases at a time**, then pause for user review.
- Run all 79 tests after each pair of phases to ensure no regressions.
- Estimated total: 3 review cycles (Phases 1-2, 3-4, 5-6).

---

## Phase 1: Secrets & Security (HIGH priority)

| # | File | Issue | Fix |
|---|------|-------|-----|
| 1 | `sakanmatch_project/settings.py:24` | SECRET_KEY hardcoded | Move to `.env`, load via `os.environ` |
| 2 | `.gitignore` | `.env` not excluded | Add `.env` entry |
| 3 | `core/management/commands/seed_data.py:41` | Password constant | Acceptable for seed data; add comment clarifying dev-only usage |

**Notes:**
- This is a university graduation project running locally; `python-dotenv` or `django-environ`
  would be overkill. Using `os.environ.get()` with a fallback is sufficient.
- The seed_data password is intentional (dev/test convenience) and documented in the docstring.
  A clarifying comment is enough.

---

## Phase 2: Unused Imports & Dead Boilerplate (HIGH priority)

| # | File | Line | Unused Import |
|---|------|------|---------------|
| 1 | `accounts/views.py` | 2 | `authenticate` |
| 2 | `profiles/views.py` | 16 | `settings` |
| 3 | `profiles/views.py` | 18 | `QuestionnaireCriterion` |
| 4 | `match_engine/views.py` | 1 | `render` |
| 5 | `match_engine/admin.py` | 1 | `admin` |
| 6 | `match_engine/tests.py` | 1 | `TestCase` |
| 7 | `match_engine/models.py` | 1 | `models` |
| 8 | `messaging/tests.py` | 17 | `LifestyleQuestionnaire` |

**Notes:**
- `match_engine/` boilerplate files (views.py, admin.py, tests.py, models.py) may become
  entirely empty or contain only a docstring after cleanup. This is fine; Django requires
  these modules to exist.

---

## Phase 3: Trailing Whitespace & Line Length (MEDIUM priority)

### Trailing Whitespace (~25 locations)
| File | Lines |
|------|-------|
| `accounts/views.py` | 24, 35, 42, 55 |
| `accounts/tests.py` | 10, 11, 27, 28, 40, 41, 55 |
| `profiles/tests.py` | 11, 14, 15, 16, 19, 22, 23, 24, 29, 32, 33, 34, 47, 68, 69, 70, 104 |

### Lines Too Long (>100 chars, ~15 locations, excluding migrations)
| File | Lines |
|------|-------|
| `accounts/admin.py` | 51 |
| `accounts/forms.py` | 18 |
| `accounts/views.py` | 31, 52 |
| `accounts/tests.py` | 61, 74, 76 |
| `accounts/models.py` | 47 |
| `profiles/admin.py` | 53, 103, 106 |
| `profiles/views.py` | 162 |
| `profiles/tests.py` | 59, 103 |
| `profiles/models.py` | 119, 243 |
| `messaging/tests.py` | 52 |

---

## Phase 4: Missing Docstrings (MEDIUM priority)

Add English docstrings to all application modules, classes, and public functions.
Skip migrations, auto-generated files, and Django boilerplate that needs none.

### Files Needing Docstrings
| File | Missing |
|------|---------|
| `accounts/forms.py` | Module + class docstrings |
| `accounts/views.py` | Module + function docstrings |
| `accounts/tests.py` | Module + class + function docstrings |
| `accounts/apps.py` | Module + class docstrings |
| `profiles/tests.py` | Module + class + function docstrings |
| `profiles/forms.py` | Class docstring (ProfileImageForm) |
| `profiles/apps.py` | Module + class docstrings |
| `messaging/templatetags/messaging_tags.py` | Module docstring |
| `messaging/apps.py` | Module + class docstrings |
| `messaging/tests.py` | Function docstring (setUp) |
| `match_engine/views.py` | Module docstring |
| `match_engine/admin.py` | Module docstring |
| `match_engine/tests.py` | Module docstring |
| `match_engine/models.py` | Module docstring |
| `match_engine/apps.py` | Module + class docstrings |
| `core/apps.py` | Module + class docstrings (if missing) |

---

## Phase 5: Code Style & Antipatterns (MEDIUM priority)

| # | File | Line | Issue | Fix |
|---|------|------|-------|-----|
| 1 | `accounts/views.py` | ~45 | `no-else-return` | Remove unnecessary else after return |
| 2 | `accounts/models.py` | ~48 | `use-set-for-membership` | Change tuple/list to set in `in` check |
| 3 | `profiles/views.py` | ~57 | `superfluous-parens` | Remove unnecessary parentheses |
| 4 | `messaging/admin.py` | ~125 | String concatenation | Use f-string |
| 5 | `messaging/views.py` | ~22 | Import order | Reorder imports (stdlib, third-party, local) |
| 6 | `messaging/tests.py` | ~167 | Unused variable `response` | Prefix with `_` or remove |

---

## Phase 6: Complex Functions & Code Quality (MEDIUM priority)

| # | File | Issue | Fix |
|---|------|-------|-----|
| 1 | `match_engine/services.py` | `calculate_compatibility()` has 22 local vars (limit 15) | Extract helper functions to reduce locals |
| 2 | `match_engine/services.py` | 3x `broad-exception-caught` | Narrow to specific exception types |

---

## False Positives (IGNORED)

The following ~650 items from the report are **not bugs** and are intentionally left unfixed:

- **~150 import-error**: Scanner could not resolve Django/cross-app imports (environment issue)
- **~200 migration file issues**: Auto-generated by Django; never manually modified
- **~40 too-few-public-methods**: Standard Django pattern (Models, Admin, Forms, AppConfig)
- **~20 invalid-name**: Django conventions (`app_name`, `setUp`, migration variables)
- **relative-beyond-top-level / no-name-in-module**: Scanner path resolution artifacts
- **import-outside-toplevel in manage.py**: Standard Django boilerplate
- **access-member-before-definition in profiles/forms.py**: Intentional Django form field reordering
