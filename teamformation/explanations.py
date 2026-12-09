"""Plain-English explanations for everything on the Design Teams page.

Single source of truth for the instructor-facing help text: what each preset
is for, what each criterion measures and how it is computed, what the weight
scale means, how the hard constraints and formation methods work, and how to
read the score and warnings. The designer page renders this text; the tests
check that every criterion and preset in the code has an entry here so the
help can never silently fall out of step with the algorithm.

Every statement here describes what the code in `scoring.py`, `optimizer.py`
and `formation_service.py` actually does. If you change a formula there,
update the matching entry here.
"""
from __future__ import annotations

from typing import Dict

# --------------------------------------------------------------------------- #
# Methodology overview
# --------------------------------------------------------------------------- #
METHODOLOGY_OVERVIEW = """
**How TeamForge builds teams — the short version**

1. **Rules first.** Hard constraints are never traded off against anything:
   team sizes, *do not place together*, *must be together*, *same section only*,
   locked students/teams, and every **serious prior conflict** a student reported
   on the survey (unless you override that pair).
2. **Then quality.** Within those rules, each possible set of teams gets a
   **formation score** from 0 to 100. It is a weighted average of the criteria
   you care about — schedule overlap, skill coverage, leadership, and so on.
   Your weights (0–5) say how much each criterion counts.
3. **Search.** The optimizer starts from a valid arrangement and then tries
   thousands of student *swaps* between teams, keeping the ones that raise the
   score (and, early on, occasionally accepting a worse one so it does not get
   stuck). Swaps keep the team sizes fixed and are rejected outright if they
   would break a hard rule.
4. **You decide.** The result is a *proposal*. You can read the diagnostics and
   warnings, move, swap, lock and regenerate, compare against a baseline, and
   only then finalize.

**Three kinds of criteria**

- **Match within a team** — teammates should be *similar* (when they can meet,
  how hard they want to work, how fast they respond). Mismatches here are the
  most common cause of team friction.
- **Diversify / cover across a team** — every team should *have* something
  (a capable writer, a willing coordinator, a mix of majors). Because the
  supply of strong students is limited, raising these weights spreads them out
  instead of stacking them on one team.
- **Preferences** — soft nudges from the survey (avoid repeat teammates, honor a
  requested teammate). These never override a hard rule.

**Missing data is skipped, not penalized.** If a criterion has no usable
answers for a team (for example, nobody on it answered the roles question), it
is left out of that team's score rather than counted as zero. Students who did
not respond are still placed and are labeled *No Survey Response*.
"""

# --------------------------------------------------------------------------- #
# Weight scale
# --------------------------------------------------------------------------- #
WEIGHT_SCALE = """
**What the 0–5 weights mean**

| Weight | Meaning |
|---|---|
| 0 | Ignore this criterion completely (it is not scored or shown) |
| 1 | Minor tie-breaker |
| 2 | Low importance |
| 3 | Moderate importance |
| 4 | High importance |
| 5 | Very high importance |

Weights are **relative**: a criterion at 4 counts twice as much as one at 2,
and raising *every* slider by the same factor changes nothing. The overall
score is

  score = Σ (weight × criterion score × team size) ÷ Σ (weight × team size)

across all teams and all criteria with a weight above 0, so larger teams count
in proportion to the students on them. Moving any slider switches the preset to
**Instructor Custom**.
"""

# --------------------------------------------------------------------------- #
# Team structure
# --------------------------------------------------------------------------- #
STRUCTURE_HELP = {
    "choose_by": (
        "**Team size** — you give a target size and TeamForge works out how many "
        "teams that means (class size ÷ target, rounded to the nearest whole team). "
        "**Number of teams** — you give the number of teams and the sizes follow."),
    "distribution": (
        "Sizes are always as even as possible and differ by at most one. Example: "
        "23 students with a target size of 5 → 5 teams of 5, 5, 5, 4, 4 — never four "
        "teams of 5 plus a lone team of 3. Swaps during the search keep these sizes "
        "fixed. With *same section only* on, each section is split separately, so "
        "sizes are balanced within each section."),
}

# --------------------------------------------------------------------------- #
# Presets
# --------------------------------------------------------------------------- #
PRESET_HELP: Dict[str, Dict[str, str]] = {
    "Balanced Teams": {
        "summary": "The default all-round setting: workable schedules, broad skill "
                   "coverage and a willing coordinator on every team, with moderate "
                   "attention to majors, experience and work habits.",
        "use_when": "You have no strong reason to favor one goal — a good starting point "
                    "for most semester-long projects.",
    },
    "Compatibility First": {
        "summary": "Puts working-together compatibility ahead of everything else: "
                   "schedule overlap and similar effort expectations at the top, then "
                   "similar work pace, response speed and meeting format. Diversity "
                   "criteria are turned down (but not off).",
        "use_when": "Teams must meet often outside class, online/hybrid sections, or "
                    "courses where past teams broke down over effort or scheduling "
                    "rather than over skills.",
    },
    "Skill Diversity": {
        "summary": "Makes sure every team can do every part of the work: overall skill "
                   "coverage and preferred-role coverage at the top, plus the individual "
                   "quantitative, writing and presentation checks (research, planning "
                   "and technology at a lower level), and a willing coordinator.",
        "use_when": "Projects with distinct deliverables (analysis, a written report, "
                    "a presentation) where a team missing one capability will struggle.",
    },
    "Academic Diversity": {
        "summary": "Mixes academic backgrounds: distinct majors on each team, and "
                   "relevant subject experience and work experience spread across "
                   "teams rather than concentrated.",
        "use_when": "Cross-functional or capstone-style projects where different "
                    "disciplinary perspectives are the point.",
    },
    "Student Preference": {
        "summary": "Gives the most room to what students asked for: honors requested "
                   "teammates where possible, avoids repeating prior teammates, and "
                   "lets students work in their preferred roles. Requests are still "
                   "soft — they never override a hard constraint or a reported conflict.",
        "use_when": "Later-term or upper-division courses where students know each "
                    "other and buy-in matters, or a second project where you want "
                    "fresh pairings.",
    },
    "Instructor Custom": {
        "summary": "Your own weights. Selecting it keeps whatever the sliders show; "
                   "moving any slider under another preset switches to this one.",
        "use_when": "You want a specific mix — for example, turning on a single skill "
                    "check (such as quantitative coverage) for one assignment.",
    },
}

# --------------------------------------------------------------------------- #
# Criteria
# --------------------------------------------------------------------------- #
# what:     what the criterion measures, in plain words
# survey:   the survey question(s) it reads
# how:      how a team's 0-100 value is computed
# raise_if: when an instructor would turn it up
CRITERION_DETAIL: Dict[str, Dict[str, str]] = {
    "schedule": {
        "what": "Whether teammates can actually meet at the same times.",
        "survey": "Weekly availability grid (7 days × 6 time blocks) and time zone.",
        "how": "Each student's blocks are shifted to Arizona time using their time "
               "zone. For every pair of teammates, shared blocks are counted and capped "
               "at 3 (3 or more shared blocks = full credit; 1 = one third). The team "
               "value is the average across all pairs.",
        "raise_if": "Teams must meet outside class, or students are spread across "
                    "time zones or have heavy work schedules.",
    },
    "meeting_format": {
        "what": "Whether teammates agree on meeting in person versus online.",
        "survey": "Meeting-format preference (1 = strongly prefer in-person … "
                  "5 = strongly prefer online).",
        "how": "Similarity score (see *How similarity is scored* below).",
        "raise_if": "Mixed online / in-person sections, or commuters alongside "
                    "on-campus students.",
    },
    "commitment": {
        "what": "Whether teammates want the same level of effort and quality.",
        "survey": "Level of effort the student wants the team to pursue (1 = meet the "
                  "basic requirements … 5 = aim for exceptional performance).",
        "how": "Similarity score.",
        "raise_if": "You want to reduce free-riding complaints and 'one person did "
                    "everything' conflicts — mismatched effort is the most common cause.",
    },
    "pace": {
        "what": "Whether teammates work on a similar timeline — early starters with "
                "early starters, deadline-driven with deadline-driven.",
        "survey": "Natural work pace (1 = finish major work as early as practical … "
                  "5 = generally prefer working close to the deadline).",
        "how": "Similarity score.",
        "raise_if": "Projects with interim milestones, where an early finisher waiting "
                    "on a last-minute teammate causes friction.",
    },
    "response": {
        "what": "Whether teammates expect similar response times to messages.",
        "survey": "Typical response time (1 = within a few hours … 4 = within 48 "
                  "hours; 5 = varies substantially by week, treated as the slow end).",
        "how": "Similarity score.",
        "raise_if": "Teams coordinate mostly by message or work asynchronously.",
    },
    "major_diversity": {
        "what": "How many different majors are represented on each team.",
        "survey": "Major.",
        "how": "Distinct majors ÷ members who reported a major. Four members from four "
               "majors = 100; four members from two majors = 50.",
        "raise_if": "The project benefits from different disciplinary perspectives.",
    },
    "experience_balance": {
        "what": "Whether every team has someone with relevant background in the "
                "course subject.",
        "survey": "Relevant subject-matter experience (1 = very little or none … "
                  "5 = extensive).",
        "how": "Full credit if anyone on the team rated 3 (moderate) or higher; "
               "otherwise the highest rating ÷ 3. A second experienced member adds "
               "nothing, so maximizing the average spreads experienced students across "
               "teams.",
        "raise_if": "Some students have taken related courses or have relevant jobs "
                    "and you do not want them clustered.",
    },
    "work_experience_balance": {
        "what": "Whether every team has someone with real work or organizational "
                "experience.",
        "survey": "Work experience (None, < 1 year, 1–2 years, 3–5 years, 6+ years).",
        "how": "Full credit if anyone on the team has 1–2 years or more; otherwise "
               "partial credit. Like experience balance, it spreads experienced "
               "students out.",
        "raise_if": "Client-facing or applied projects, or a mix of traditional and "
                    "working students.",
    },
    "skill_coverage": {
        "what": "How many of the nine survey skills each team can cover.",
        "survey": "Self-ratings (1–5) on nine skills: quantitative, Excel, research, "
                  "writing, presentation, planning, creative ideation, AI/technology, "
                  "facilitation.",
        "how": "For each skill: full credit if anyone on the team rated it 3 "
               "(competent) or higher, otherwise the highest rating ÷ 3. The team "
               "value is the average across the nine skills.",
        "raise_if": "Almost always useful — it is the main guard against a team that "
                    "cannot do part of the assignment.",
    },
    "quant_balance": {
        "what": "Whether every team has a capable quantitative analyst.",
        "survey": "Self-rating: quantitative analysis and working with numbers.",
        "how": "Full credit if anyone rated 3+ on this one skill; otherwise the highest "
               "rating ÷ 3. Off (0) by default — turn it on to make this skill count "
               "on its own, on top of overall skill coverage.",
        "raise_if": "The deliverable needs real analysis (forecasting, financial "
                    "modeling, statistics).",
    },
    "writing_balance": {
        "what": "Whether every team has a capable writer/editor.",
        "survey": "Self-rating: professional writing and editing.",
        "how": "Same rule as the other single-skill checks (3+ = full credit). Off by "
               "default.",
        "raise_if": "A written report or paper carries much of the grade.",
    },
    "presentation_balance": {
        "what": "Whether every team has a capable presenter.",
        "survey": "Self-rating: presentation and public speaking.",
        "how": "Same rule as the other single-skill checks. Off by default.",
        "raise_if": "The project ends in a presentation or pitch.",
    },
    "research_balance": {
        "what": "Whether every team has a capable researcher.",
        "survey": "Self-rating: research and finding credible information.",
        "how": "Same rule as the other single-skill checks. Off by default.",
        "raise_if": "Literature reviews, industry analysis or case research.",
    },
    "planning_balance": {
        "what": "Whether every team has someone who can plan and keep work on track.",
        "survey": "Self-rating: project planning, scheduling, keeping work on track.",
        "how": "Same rule as the other single-skill checks. Off by default.",
        "raise_if": "Long projects with many milestones.",
    },
    "tech_balance": {
        "what": "Whether every team has someone comfortable with AI and digital tools.",
        "survey": "Self-rating: AI tools, digital tools, technology troubleshooting.",
        "how": "Same rule as the other single-skill checks. Off by default.",
        "raise_if": "The project requires software, data tools, or AI-assisted work.",
    },
    "leadership": {
        "what": "Whether every team has a student willing to coordinate — without "
                "piling several would-be leaders onto one team.",
        "survey": "Preference for a coordination/leadership role (1 = strongly prefer "
                  "not to … 5 = strongly prefer to lead). 'Willing' means 4 or 5.",
        "how": "No willing member = 0. One or two willing = 100. Three = 85, four = 70, "
               "five or more = 60, because competing coordinators can also cause "
               "friction.",
        "raise_if": "Almost always — teams with nobody willing to coordinate are a "
                    "common failure pattern.",
    },
    "role_coverage": {
        "what": "How many different contribution roles students want to play on "
                "each team.",
        "survey": "Up to three preferred roles (coordinator, analyst, researcher, "
                  "writer, presenter, creative strategist, technology specialist, "
                  "quality checker, facilitator). 'No strong preference' is ignored.",
        "how": "Distinct roles on the team ÷ team size (capped at 6). A team of 4 "
               "covering 4 or more distinct roles = 100.",
        "raise_if": "You want students to be able to work in roles they chose.",
    },
    "avoid_repeats": {
        "what": "Whether students are placed with people they have already done a "
                "substantial team project with.",
        "survey": "Classmates previously teamed with (up to three).",
        "how": "Share of teammate pairs that have NOT worked together before. A pair "
               "counts as a repeat if either student listed the other.",
        "raise_if": "Cohort programs where students keep ending up together, or a "
                    "second project in the same course.",
    },
    "preferred": {
        "what": "Whether students who named a preferred teammate got them.",
        "survey": "One optional preferred classmate.",
        "how": "Share of students with a request whose requested classmate is on "
               "their team. Soft goal only — never a guarantee, and never overrides "
               "a do-not-pair or reported conflict.",
        "raise_if": "Buy-in matters more than mixing; usually kept low.",
    },
}

SIMILARITY_HOW = """
**How similarity is scored (meeting format, commitment, pace, response time)**

These questions use a 1–5 scale. For each team TeamForge takes the population
standard deviation of the answers and scores the team as

  similarity = 1 − (standard deviation ÷ 2)

shown as 0–100. Everyone giving the same answer = 100; two students answering
3 and 4 = 75; a team split evenly between 1 and 5 = 0. At least two answers are
needed, otherwise the criterion is skipped for that team.
"""

COVERAGE_HOW = """
**How coverage is scored (skills, experience)**

A team gets full credit for a skill when *at least one* member rated it 3
(competent) or higher; otherwise it gets the strongest member's rating ÷ 3.
A second or third strong member adds nothing to that team. That is deliberate:
since the score is averaged across teams, the optimizer gains more by giving a
team without a strong writer its first one than by adding another writer to a
team that already has one — so capable students get spread out.
"""

# --------------------------------------------------------------------------- #
# Hard constraints
# --------------------------------------------------------------------------- #
CONSTRAINT_HELP = {
    "overview": (
        "Hard constraints are rules, not preferences: the optimizer never makes a "
        "swap that breaks one, whatever it would do to the score. The formation "
        "score only ranks arrangements that already obey them."),
    "conflicts": (
        "**Serious prior conflicts (automatic hard block).** When a student answers "
        "*Yes* to the confidential survey question about a serious prior team "
        "conflict and names a classmate, those two students are never placed on the "
        "same team. This applies automatically to every generation and regeneration, "
        "and Finalize treats a violation like any other hard-constraint violation. "
        "The question tells students it is *not for ordinary preferences*, so a report "
        "is treated as a real risk rather than a soft nudge. "
        "**Override:** if after reading the description you decide the pair can work "
        "together (for example, the issue has been resolved), tick *Override* for that "
        "pair. The optimizer then ignores that report, and the team card notes that "
        "the pair is together by your decision. Reports that name nobody, or name a "
        "student no longer on the active roster, are listed for your review but "
        "cannot be enforced automatically — add a do-not-pair yourself if needed. "
        "Reports and descriptions are instructor-only: they never appear in student "
        "views, student emails, or student-facing exports."),
    "cannot": (
        "**Do not place together.** A pair you enter here is never put on the same "
        "team. Use it for concerns that did not come through the survey."),
    "must": (
        "**Must be together.** A pair (or a chain of pairs) that must share a team, "
        "for example students continuing a project. If a must-be-together link "
        "forces two students with an enforced conflict onto the same team, the two "
        "rules cannot both be met: TeamForge flags it so you can remove the link or "
        "override the conflict."),
    "section": (
        "**Same section only.** Each section is solved as its own sub-problem, so "
        "no team mixes sections. With *Number of teams*, teams are shared out across "
        "sections in proportion to section size."),
    "locks": (
        "**Locks** (under *Manual adjustments → Lock & regenerate*). A locked team "
        "keeps its exact members; a locked student stays on their current team. "
        "*Regenerate unlocked students* re-optimizes everyone else into the remaining "
        "seats while keeping the current number and sizes of teams."),
    "infeasible": (
        "If the rules cannot all be satisfied (for example, a student has conflicts "
        "with members of every team that has room), TeamForge places everyone anyway, "
        "repairs what it can, and shows a ⛔ warning for whatever remains so you can "
        "fix it by hand. It never silently drops a student."),
}

# --------------------------------------------------------------------------- #
# Formation methods
# --------------------------------------------------------------------------- #
METHOD_HELP: Dict[str, str] = {
    "linear": (
        "**Multiple linear regression (weighted-criteria model) — recommended.** "
        "The objective is a linear model: the formation score is a weighted sum of "
        "the criterion scores, with your 0–5 weights as the coefficients. (A true "
        "regression would estimate those coefficients from measured team outcomes, "
        "which a new roster does not have, so you set them instead.) The model is "
        "optimized with *simulated annealing*: starting from a valid arrangement, it "
        "tries random swaps of two students on different teams. Improvements are "
        "always kept; early in the run a worse swap is sometimes accepted too, with a "
        "probability that shrinks as the run 'cools', so the search can escape a "
        "local optimum. The best arrangement seen is returned. It runs 250 swap "
        "attempts per student (at least 3,000, at most 80,000)."),
    "hill": (
        "**Weighted linear model — hill climbing.** Same model and same number of "
        "swap attempts, but only swaps that raise the score are kept. Usually close "
        "to simulated annealing, occasionally a little lower because it can stop at "
        "a local optimum."),
    "greedy": (
        "**Greedy construction (fast).** Builds one valid arrangement and stops — no "
        "score optimization. Must-be-together groups and locked students are placed "
        "first; everyone else goes, in random order, to the least-full team where "
        "they break no rule. Useful as a quick baseline."),
    "random": (
        "**Random baseline.** A valid arrangement with no optimization at all. Save "
        "an optimized run as a baseline and compare it to this (or the reverse) to see "
        "how much the optimization is adding. In the current version it uses the same "
        "rule-respecting construction as Greedy, so the two produce the same kind of "
        "result."),
}

SEED_HELP = (
    "The random seed makes a run reproducible: the same seed, roster and settings "
    "give the same teams. 0 = a new seed each time (the seed actually used is shown "
    "after generating and saved, so you can reproduce it later). **Generate "
    "alternative** always uses a fresh seed, which is a quick way to see other "
    "arrangements of similar quality.")

# --------------------------------------------------------------------------- #
# Reading the results
# --------------------------------------------------------------------------- #
RESULTS_HELP = """
**Overall formation score (0–100).** How well the proposed teams meet *your*
weighted criteria, averaged across all teams. It is not an absolute grade:
changing the weights changes the score, and many classes cannot reach 100 (for
example, if there are fewer willing coordinators than teams). Compare scores
between runs that use the same weights.

**Criterion cards.** Each card is that criterion's average across all teams
(0–100), for every criterion with a weight above 0. Hover the (?) for details.

**Warnings.** Specific problems to look at, team by team:
- no member rated 3+ in quantitative analysis, or no strong writer (max writing
  rating below 3);
- no student willing to coordinate (no leadership answer of 4 or 5);
- poor schedule overlap (schedule compatibility below 34);
- one or more pairs who have worked together before;
- ⛔ a hard-rule violation — a reported conflict or a do-not-pair pair on the
  same team (usually only after a manual move);
- ℹ️ a reported conflict you overrode, as a reminder.

Warnings are checks, not rules: a team can be the best available arrangement and
still carry one.

**Team profile line** (under each proposed team). Quantitative, Writing,
Presentation, Technology: *Strong* = someone rated 4+, *Moderate* = best rating
3, *Limited* = nobody above 2. Leadership: *Covered* if someone is willing to
coordinate. Schedule overlap and Commitment alignment: *High* (66+),
*Moderate* (34–65) or *Low* (below 34).

**What-if baseline.** Save the current teams as a baseline, change weights,
size or method, regenerate, and see the change in every metric side by side.

**Manual adjustments.** Move, swap, rename, add or delete teams. Every edit
re-scores immediately, and the ⛔ warnings tell you if an edit broke a rule.
"""


def criterion_tooltip(key: str) -> str:
    """Compact text for a slider or metric tooltip."""
    d = CRITERION_DETAIL.get(key)
    if not d:
        return ""
    return (f"{d['what']}\n\nSurvey: {d['survey']}\n\nHow it's scored: {d['how']}"
            f"\n\nRaise it when: {d['raise_if']}")


def preset_tooltip(name: str) -> str:
    d = PRESET_HELP.get(name)
    if not d:
        return ""
    return f"{d['summary']}\n\nUse when: {d['use_when']}"
