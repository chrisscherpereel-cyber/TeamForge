"""⑤ Design Teams — structure, criteria, generation, diagnostics, manual editing.

Every generation is a *proposed scenario* held in session state until the
instructor finalizes it. Diagnostics recompute on every render, so any manual
edit immediately updates the scores and warnings.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import survey_service as svc
from .. import formation_service as fsvc
from .. import scoring
from .. import conflicts as conflict_rules
from .. import explanations as ex
from ..optimizer import generate, team_size_distribution
from ..ingest import name_key
from ..ui_helpers import FULL_WIDTH


# Formation methods offered in the dropdown (label -> optimizer method key).
_METHODS = {
    "Multiple linear regression (weighted-criteria model)": "linear",
    "Weighted linear model — hill climbing": "hill",
    "Greedy construction (fast)": "greedy",
    "Random baseline": "random",
}


# --------------------------------------------------------------------------- #
def _dstate(ctx):
    return st.session_state.setdefault(f"design::{ctx.slug}", {})


def _active_students(ctx):
    return svc.load_students_for_formation(ctx.vault, ctx.slug)


def render(ctx):
    st.subheader("Design teams")
    students = _active_students(ctx)
    n = len(students)
    if n < 2:
        st.info("Need at least two active students. Import a roster and collect responses.")
        return
    resp = sum(1 for s in students if s["responded"])
    st.caption(f"{n} active student(s) · {resp} with a survey response · "
               f"{n - resp} labeled **No Survey Response** (still assignable).")

    cfg = fsvc.load_config(ctx.vault, ctx.slug)
    _render_guide()

    # ---- Team structure --------------------------------------------------
    st.markdown("##### Team structure", help=ex.STRUCTURE_HELP["distribution"])
    c1, c2 = st.columns(2)
    mode = c1.radio("Choose by", ["Team size", "Number of teams"],
                    index=0 if cfg["structure_mode"] == "size" else 1, horizontal=True,
                    help=ex.STRUCTURE_HELP["choose_by"])
    if mode == "Team size":
        cfg["structure_mode"] = "size"
        cfg["team_size"] = int(c2.number_input(
            "Target team size", 2, max(2, n), int(cfg.get("team_size", 4) or 4),
            help="The size you are aiming for. The number of teams is class size ÷ this "
                 "target, rounded; sizes are then evened out so they differ by at most one."))
        sizes = team_size_distribution(n, size=cfg["team_size"])
    else:
        cfg["structure_mode"] = "num_teams"
        cfg["num_teams"] = int(c2.number_input(
            "Number of teams", 1, n, int(cfg.get("num_teams") or max(1, n // 4)),
            help="Exactly this many teams; students are shared out so team sizes "
                 "differ by at most one."))
        sizes = team_size_distribution(n, num_teams=cfg["num_teams"])
    st.caption(f"Proposed distribution: **{len(sizes)} teams** → sizes "
               f"{', '.join(map(str, sizes))} (sizes never differ by more than one)")

    # ---- Criteria & preset ----------------------------------------------
    st.markdown("##### Formation criteria",
                help="What makes a good team for this assignment. Pick a preset as a "
                     "starting point, then fine-tune the weights if you want.")
    preset = st.selectbox("Preset", fsvc.PRESET_NAMES,
                          index=fsvc.PRESET_NAMES.index(cfg.get("preset", "Balanced Teams"))
                          if cfg.get("preset") in fsvc.PRESET_NAMES else 0,
                          help="\n\n".join(f"**{nm}** — {ex.PRESET_HELP[nm]['summary']}"
                                            for nm in fsvc.PRESET_NAMES))
    if preset != cfg.get("preset"):
        cfg["preset"] = preset
        if fsvc.PRESETS[preset] is not None:
            cfg["weights"] = dict(fsvc.PRESETS[preset])
            for k, v in cfg["weights"].items():          # sync sliders to the preset
                st.session_state[f"w_{ctx.slug}_{k}"] = int(v)
    weights = dict(cfg.get("weights") or scoring.default_weights())
    _render_preset_summary(preset, weights)
    with st.expander("Adjust weights (0 = ignore … 5 = very high)"):
        st.caption("Sliders override the preset (which switches to Instructor Custom). "
                   "Weights are relative: a 4 counts twice as much as a 2. Hover the (?) "
                   "on any slider for what it measures and how it is scored.")
        changed = False
        for cat, title, blurb in [
                (scoring.MATCH, "Match within a team",
                 "Teammates should be similar — mismatches here cause most team friction."),
                (scoring.DIVERSIFY, "Diversify / cover across a team",
                 "Every team should have this — raising these spreads strong students out."),
                (scoring.PREFERENCE, "Preferences",
                 "Soft nudges from the survey; never override a hard constraint.")]:
            st.markdown(f"**{title}** — {blurb}")
            for key, crit in scoring.CRITERIA.items():
                if crit.category != cat:
                    continue
                wkey = f"w_{ctx.slug}_{key}"
                if wkey not in st.session_state:
                    st.session_state[wkey] = int(weights.get(key, crit.default))
                nv = st.slider(crit.label, 0, 5, key=wkey, help=ex.criterion_tooltip(key))
                if nv != weights.get(key):
                    changed = True
                weights[key] = nv
        if changed:
            cfg["preset"] = "Instructor Custom"
    cfg["weights"] = weights

    # ---- Hard constraints ------------------------------------------------
    reports = conflict_rules.reported_conflicts(students)
    enforced = conflict_rules.blocking_pairs(students, cfg.get("conflict_overrides"))
    label = "Hard constraints (reported conflicts, do-not-pair, must-pair, sections)"
    if reports:
        label += f" · {len(enforced)} conflict block(s) active"
    with st.expander(label, expanded=bool(reports)):
        st.caption(ex.CONSTRAINT_HELP["overview"])
        _render_conflicts(cfg, students, reports)
        st.divider()
        cfg["same_section_only"] = st.checkbox(
            "Keep students in the same section together (never mix sections)",
            value=cfg.get("same_section_only", False), help=ex.CONSTRAINT_HELP["section"])
        names = [s["name"] for s in students]
        _pair_editor(cfg, "cannot_pairs", "⛔ Do not place together", names,
                     help_text=ex.CONSTRAINT_HELP["cannot"])
        _pair_editor(cfg, "must_pairs", "🔗 Must be together", names,
                     help_text=ex.CONSTRAINT_HELP["must"])
        for a, b in conflict_rules.must_pair_clashes(cfg.get("must_pairs"), students,
                                                     cfg.get("conflict_overrides")):
            st.error(f"⛔ Must-be-together links force **{a}** and **{b}** onto the same "
                     f"team, but they have a reported serious conflict. Remove a link or "
                     f"override the conflict — both rules cannot be met.")

    fsvc.save_config(ctx.vault, ctx.slug, cfg)

    # ---- Method + Generate ----------------------------------------------
    st.markdown("##### Generate")
    method_label = st.selectbox(
        "Formation method", list(_METHODS.keys()),
        index=list(_METHODS.values()).index(cfg.get("method", "linear"))
        if cfg.get("method", "linear") in _METHODS.values() else 0,
        help="\n\n".join(ex.METHOD_HELP[m] for m in _METHODS.values()))
    cfg["method"] = _METHODS[method_label]
    st.caption(ex.METHOD_HELP[cfg["method"]])
    g1, g2, g3 = st.columns([1, 1, 2])
    seed_in = g3.number_input("Random seed (0 = new each time)", 0, 2**31 - 1,
                              int(cfg.get("seed", 0) or 0), help=ex.SEED_HELP)
    if g1.button("⚙️ Generate teams", type="primary"):
        _generate(ctx, students, cfg, sizes, mode, seed=(seed_in or None), fresh=True)
    if g2.button("🎲 Generate alternative"):
        _generate(ctx, students, cfg, sizes, mode, seed=None, fresh=True)

    design = _dstate(ctx)
    if not design.get("teams"):
        saved = fsvc.load_proposed(ctx.vault, ctx.slug)
        hydrated = fsvc.rehydrate_proposed(saved, students) if saved else None
        if hydrated:
            st.session_state[f"design::{ctx.slug}"] = hydrated
            design = hydrated
            st.caption("Restored your last proposed teams from storage.")
    if not design.get("teams"):
        st.info("Set your structure and criteria, then generate teams.")
        return

    # keep the proposal current with any roster changes (assign new students)
    _reconcile_unassigned(design, students)
    fsvc.save_proposed(ctx.vault, ctx.slug, design)   # persist so a reload restores it

    weights = cfg["weights"]
    cannot = {frozenset({name_key(a), name_key(b)}) for a, b in cfg.get("cannot_pairs", [])}
    pair_sets = {
        "cannot_pairs": cannot,
        "conflict_pairs": conflict_rules.blocking_keys(students, cfg.get("conflict_overrides")),
        "overridden_pairs": conflict_rules.overridden_keys(students,
                                                           cfg.get("conflict_overrides")),
    }
    _render_diagnostics(design, weights, pair_sets, seed=design.get("seed"))
    _render_baseline_compare(ctx, design, weights)
    _render_teams(ctx, design, weights, pair_sets)
    _render_manual(ctx, design, students)

    # hand the proposal to Finalize
    st.session_state[f"proposed::{ctx.slug}"] = design


# --------------------------------------------------------------------------- #
# Generation + reconciliation
# --------------------------------------------------------------------------- #
def _generate(ctx, students, cfg, sizes, mode, seed, fresh):
    kwargs = dict(cannot_pairs=cfg.get("cannot_pairs"), must_pairs=cfg.get("must_pairs"),
                  same_section_only=cfg.get("same_section_only", False), seed=seed,
                  method=cfg.get("method", "linear"),
                  conflict_overrides=cfg.get("conflict_overrides"))
    if mode == "Team size":
        kwargs["size"] = cfg["team_size"]
    else:
        kwargs["num_teams"] = cfg["num_teams"]
    res = generate(students, cfg["weights"], **kwargs)
    d = _dstate(ctx)
    d["teams"] = [list(t) for t in res.teams]
    d["names"] = [f"Team {i+1}" for i in range(len(res.teams))]
    d["locked_teams"] = [False] * len(res.teams)
    d["locked_students"] = {}
    d["seed"] = res.seed
    cfg["seed"] = res.seed
    fsvc.save_config(ctx.vault, ctx.slug, cfg)
    fsvc.save_proposed(ctx.vault, ctx.slug, d)
    st.success(f"Generated {len(res.teams)} teams (seed {res.seed}, score {res.objective}/100).")
    if res.meta.get("violations"):
        st.error(f"⛔ {res.meta['violations']} do-not-pair / conflict pair(s) could not be "
                 f"separated under the current rules — see the warnings below.")


def _reconcile_unassigned(design, students):
    assigned = {name_key(m["name"]) for t in design["teams"] for m in t}
    for s in students:
        if name_key(s["name"]) not in assigned:
            # place onto the smallest team so nobody is silently dropped
            smallest = min(range(len(design["teams"])), key=lambda i: len(design["teams"][i]))
            design["teams"][smallest].append(s)
    # drop anyone no longer active (excluded/removed)
    active_keys = {name_key(s["name"]) for s in students}
    for i, t in enumerate(design["teams"]):
        design["teams"][i] = [m for m in t if name_key(m["name"]) in active_keys]


# --------------------------------------------------------------------------- #
# Diagnostics
# --------------------------------------------------------------------------- #
def _parsed(design):
    return [[scoring.parse_student(m) for m in t] for t in design["teams"]]


def _render_diagnostics(design, weights, pair_sets, seed=None):
    parsed = _parsed(design)
    diag = scoring.configuration_diagnostics(parsed, weights)
    st.markdown("##### Formation quality", help=ex.RESULTS_HELP)
    st.metric("Overall formation score", f"{diag['overall']} / 100",
              help=scoring.OVERALL_HELP)
    comps = diag["components"]
    if comps:
        items = list(comps.items())
        cols = st.columns(min(4, len(items)))
        for i, (k, v) in enumerate(items):
            crit = scoring.CRITERIA.get(k)
            cols[i % len(cols)].metric(crit.label if crit else k, f"{v}",
                                       help=ex.criterion_tooltip(k)
                                       or scoring.CRITERION_HELP.get(k))
    # warnings
    warns = []
    for i, team in enumerate(parsed):
        warns.extend(scoring.team_warnings(team, design["names"][i], **pair_sets))
    if warns:
        st.markdown("**Warnings**", help="Checks, not rules — except ⛔, which marks a "
                    "hard-constraint violation. See the guide at the top for thresholds.")
        for w in warns:
            _show_warning(w)
    else:
        st.success("No warnings — no hard-constraint violations or coverage gaps detected.")
    design["_diag"] = diag


def _render_baseline_compare(ctx, design, weights):
    with st.expander("What-if: compare against a saved baseline"):
        c1, c2 = st.columns(2)
        if c1.button("📌 Save current as baseline"):
            st.session_state[f"baseline::{ctx.slug}"] = {
                "teams": [list(t) for t in design["teams"]],
                "diag": design.get("_diag")}
            st.success("Baseline saved. Change weights/size and regenerate to compare.")
        base = st.session_state.get(f"baseline::{ctx.slug}")
        if base and base.get("diag"):
            cur = design.get("_diag", {})
            rows = [{"Metric": "Overall", "Baseline": base["diag"]["overall"],
                     "Current": cur.get("overall"),
                     "Δ": cur.get("overall", 0) - base["diag"]["overall"]}]
            for k, v in (cur.get("components") or {}).items():
                crit = scoring.CRITERIA.get(k)
                bv = base["diag"]["components"].get(k)
                rows.append({"Metric": crit.label if crit else k,
                             "Baseline": bv, "Current": v,
                             "Δ": (v - bv) if bv is not None else None})
            c2.dataframe(pd.DataFrame(rows), **FULL_WIDTH, hide_index=True)


# --------------------------------------------------------------------------- #
# Team display
# --------------------------------------------------------------------------- #
def _profile(team):
    p = [scoring.parse_student(m) for m in team]

    def strong(skill):
        vals = [s["skills"].get(skill) for s in p if s["skills"].get(skill) is not None]
        if not vals:
            return "—"
        mx = max(vals)
        return "Strong" if mx >= 4 else ("Moderate" if mx >= 3 else "Limited")

    lead = [s["leadership"] for s in p if s["leadership"] is not None]
    sched = scoring.c_schedule(p)
    commit = scoring.c_commitment(p)
    return {
        "Quantitative": strong("quant"), "Writing": strong("writing"),
        "Presentation": strong("presentation"), "Technology": strong("tech"),
        "Leadership": "Covered" if (lead and max(lead) >= 4) else "None willing",
        "Schedule overlap": _band(sched), "Commitment alignment": _band(commit),
    }


def _band(v):
    if v is None:
        return "—"
    return "High" if v >= 0.66 else ("Moderate" if v >= 0.34 else "Low")


def _show_warning(w):
    if w.startswith("⛔"):
        st.error(w)
    elif w.startswith("ℹ️"):
        st.info(w)
    else:
        st.warning(w)


def _render_teams(ctx, design, weights, pair_sets):
    st.markdown("##### Proposed teams",
                help="Each team's members, a one-line profile (Strong = someone rated 4+, "
                     "Moderate = best rating 3, Limited = nobody above 2; High/Moderate/Low "
                     "bands at 66 and 34), a short explanation, and its warnings.")
    for i, team in enumerate(design["teams"]):
        parsed = [scoring.parse_student(m) for m in team]
        wl = scoring.team_warnings(parsed, design["names"][i], **pair_sets)
        flag = " ⚠️" if wl else ""
        with st.expander(f"**{design['names'][i]}** — {len(team)} members{flag}",
                         expanded=(len(design["teams"]) <= 6)):
            for m in team:
                major = m.get("major") or ("no survey response" if not m.get("responded") else "—")
                st.write(f"• {m['name']} — {major}")
            prof = _profile(team)
            st.caption(" · ".join(f"{k}: **{v}**" for k, v in prof.items()))
            st.info(scoring.explain_team(parsed, design["names"][i]))
            if wl:
                for w in wl:
                    _show_warning(w)


# --------------------------------------------------------------------------- #
# Manual editing + locking + regenerate
# --------------------------------------------------------------------------- #
def _render_manual(ctx, design, students):
    st.divider()
    st.markdown("##### Manual adjustments")
    teams = design["teams"]
    names = design["names"]
    tlabels = [f"{i}: {names[i]}" for i in range(len(teams))]
    student_labels = [f"{i}·{m['name']}" for i in range(len(teams)) for m in teams[i]]

    tab_move, tab_swap, tab_lock, tab_struct = st.tabs(
        ["Move / assign", "Swap", "Lock & regenerate", "Rename / add / delete"])

    with tab_move:
        c1, c2 = st.columns(2)
        who = c1.selectbox("Student", student_labels, key="mv_who") if student_labels else None
        to = c2.selectbox("Move to team", tlabels, key="mv_to") if tlabels else None
        if who and to and st.button("Move", key="mv_go"):
            ti = int(who.split("·", 1)[0]); nm = who.split("·", 1)[1]
            dest = int(to.split(":", 1)[0])
            _move(teams, ti, nm, dest)
            st.rerun()

    with tab_swap:
        c1, c2 = st.columns(2)
        a = c1.selectbox("Student A", student_labels, key="sw_a") if student_labels else None
        b = c2.selectbox("Student B", student_labels, key="sw_b") if student_labels else None
        if a and b and a != b and st.button("Swap", key="sw_go"):
            _swap(teams, a, b)
            st.rerun()

    with tab_lock:
        st.caption(ex.CONSTRAINT_HELP["locks"])
        for i in range(len(teams)):
            design["locked_teams"][i] = st.checkbox(
                f"Lock {names[i]}", value=design["locked_teams"][i], key=f"lockt_{i}")
        locked_students = st.multiselect(
            "Lock individual students in place",
            [m["name"] for t in teams for m in t],
            default=list(design.get("locked_students", {}).keys()), key="locks_ms")
        # map locked student -> current team index
        pos_of = {m["name"]: i for i in range(len(teams)) for m in teams[i]}
        design["locked_students"] = {nm: pos_of[nm] for nm in locked_students if nm in pos_of}
        cfg = fsvc.load_config(ctx.vault, ctx.slug)
        if st.button("🔁 Regenerate unlocked students", key="regen_go"):
            locked_assignments = {name_key(nm): idx
                                  for nm, idx in design["locked_students"].items()}
            res = generate(students, cfg["weights"], initial_teams=teams,
                           locked_teams=[i for i, v in enumerate(design["locked_teams"]) if v],
                           locked_assignments=locked_assignments,
                           cannot_pairs=cfg.get("cannot_pairs"),
                           must_pairs=cfg.get("must_pairs"), seed=None,
                           method=cfg.get("method", "linear"),
                           conflict_overrides=cfg.get("conflict_overrides"))
            design["teams"] = [list(t) for t in res.teams]
            st.success(f"Regenerated unlocked students (score {res.objective}/100).")
            st.rerun()

    with tab_struct:
        c1, c2 = st.columns(2)
        ren = c1.selectbox("Rename team", tlabels, key="rn_pick") if tlabels else None
        newname = c2.text_input("New name", key="rn_name")
        if ren and newname and st.button("Rename", key="rn_go"):
            names[int(ren.split(":", 1)[0])] = newname
            st.rerun()
        if st.button("➕ Add empty team", key="addteam"):
            teams.append([]); names.append(f"Team {len(teams)}")
            design["locked_teams"].append(False)
            st.rerun()
        empties = [f"{i}: {names[i]}" for i in range(len(teams)) if not teams[i]]
        if empties:
            de = st.selectbox("Delete empty team", empties, key="del_pick")
            if st.button("Delete", key="del_go"):
                di = int(de.split(":", 1)[0])
                teams.pop(di); names.pop(di); design["locked_teams"].pop(di)
                st.rerun()


def _move(teams, ti, name, dest):
    for k, m in enumerate(teams[ti]):
        if m["name"] == name:
            student = teams[ti].pop(k)
            teams[dest].append(student)
            return


def _swap(teams, a, b):
    ai, an = int(a.split("·", 1)[0]), a.split("·", 1)[1]
    bi, bn = int(b.split("·", 1)[0]), b.split("·", 1)[1]
    ak = next(k for k, m in enumerate(teams[ai]) if m["name"] == an)
    bk = next(k for k, m in enumerate(teams[bi]) if m["name"] == bn)
    teams[ai][ak], teams[bi][bk] = teams[bi][bk], teams[ai][ak]


def _pair_editor(cfg, field, label, names, help_text=None):
    st.markdown(f"**{label}**", help=help_text)
    pairs = cfg.setdefault(field, [])
    c1, c2, c3 = st.columns([2, 2, 1])
    a = c1.selectbox("Student", [""] + names, key=f"{field}_a")
    b = c2.selectbox("and", [""] + names, key=f"{field}_b")
    if c3.button("Add", key=f"{field}_add") and a and b and a != b:
        if [a, b] not in pairs and [b, a] not in pairs:
            pairs.append([a, b])
    for i, (x, y) in enumerate(list(pairs)):
        cc1, cc2 = st.columns([4, 1])
        cc1.write(f"— {x} ↔ {y}")
        if cc2.button("Remove", key=f"{field}_rm_{i}"):
            pairs.remove([x, y])
            st.rerun()


# --------------------------------------------------------------------------- #
# Explanations + reported conflicts
# --------------------------------------------------------------------------- #
def _render_guide():
    """Collapsible guide to the methodology and every setting on this page."""
    with st.expander("📘 How team design works — methodology and every setting explained"):
        t_over, t_pre, t_crit, t_hard, t_meth, t_read = st.tabs(
            ["Overview", "Presets", "Criteria", "Hard constraints", "Methods & seed",
             "Reading the results"])
        with t_over:
            st.markdown(ex.METHODOLOGY_OVERVIEW)
            st.markdown(ex.WEIGHT_SCALE)
            st.markdown("**Team structure.** " + ex.STRUCTURE_HELP["choose_by"] + " "
                        + ex.STRUCTURE_HELP["distribution"])
        with t_pre:
            for nm in fsvc.PRESET_NAMES:
                d = ex.PRESET_HELP[nm]
                st.markdown(f"**{nm}** — {d['summary']}  \n*Use when:* {d['use_when']}")
            st.markdown("**Weights loaded by each preset** (0 = ignored)")
            st.dataframe(_preset_table(), **FULL_WIDTH)
        with t_crit:
            st.markdown(ex.SIMILARITY_HOW)
            st.markdown(ex.COVERAGE_HOW)
            for cat, title in [(scoring.MATCH, "Match within a team"),
                               (scoring.DIVERSIFY, "Diversify / cover across a team"),
                               (scoring.PREFERENCE, "Preferences")]:
                st.markdown(f"#### {title}")
                for key, crit in scoring.CRITERIA.items():
                    if crit.category != cat:
                        continue
                    d = ex.CRITERION_DETAIL[key]
                    st.markdown(
                        f"**{crit.label}** (default weight {crit.default}) — {d['what']}  \n"
                        f"*Survey:* {d['survey']}  \n"
                        f"*How it's scored:* {d['how']}  \n"
                        f"*Raise it when:* {d['raise_if']}")
        with t_hard:
            st.markdown(ex.CONSTRAINT_HELP["overview"])
            for k in ("conflicts", "cannot", "must", "section", "locks", "infeasible"):
                st.markdown(ex.CONSTRAINT_HELP[k])
        with t_meth:
            for m in _METHODS.values():
                st.markdown(ex.METHOD_HELP[m])
            st.markdown("**Random seed.** " + ex.SEED_HELP)
        with t_read:
            st.markdown(ex.RESULTS_HELP)


def _preset_table():
    rows = []
    for key, crit in scoring.CRITERIA.items():
        row = {"Criterion": crit.label}
        for nm, w in fsvc.PRESETS.items():
            if w is not None:
                row[nm] = w.get(key, 0)
        rows.append(row)
    return pd.DataFrame(rows).set_index("Criterion")


def _render_preset_summary(preset, weights):
    d = ex.PRESET_HELP.get(preset)
    if not d:
        return
    top = sorted(((w, scoring.CRITERIA[k].label) for k, w in weights.items()
                  if k in scoring.CRITERIA and w >= 4), reverse=True)
    emph = ", ".join(f"{lbl} ({w})" for w, lbl in top) or "no criterion above 3"
    st.caption(f"**{preset}:** {d['summary']} *Use when:* {d['use_when']}  \n"
               f"Highest weights now: {emph}.")


def _render_conflicts(cfg, students, reports):
    st.markdown("**🚫 Serious prior conflicts reported on the survey (automatic hard block)**",
                help=ex.CONSTRAINT_HELP["conflicts"])
    if not reports:
        st.caption("No student has reported a serious prior conflict. Any future report "
                   "is enforced automatically as a do-not-place-together rule.")
        return
    st.caption("Each pair below is kept on separate teams unless you tick **Override**. "
               "Instructor-only — never shown to students.")
    overrides = [list(p) for p in (cfg.get("conflict_overrides") or [])]
    ov_keys = conflict_rules.override_keys(overrides)

    grouped = {}
    unenforceable = []
    for r in reports:
        if r["key"] is None:
            unenforceable.append(r)
        else:
            grouped.setdefault(r["key"], []).append(r)

    new_overrides = []
    for i, (key, items) in enumerate(grouped.items()):
        first = items[0]
        pair_label = f"{first['reporter']} ↔ {first['other']}"
        who = " and ".join(sorted({r["reporter"] for r in items}))
        c1, c2 = st.columns([4, 1])
        is_ov = key in ov_keys
        status = "✅ overridden — may be placed together" if is_ov else "⛔ hard block"
        c1.markdown(f"**{pair_label}** · {status}  \nReported by {who}")
        for r in items:
            if r["text"]:
                c1.caption(f"{r['reporter']}: “{r['text']}”")
        ck = "cov_" + "__".join(sorted(key))
        if c2.checkbox("Override", value=is_ov, key=ck,
                       help="Allow these two students on the same team. Only do this "
                            "after reviewing the report; it is recorded in the saved "
                            "formation settings."):
            new_overrides.append([first["reporter"], first["other"]])
    # keep overrides for pairs not currently in the active roster, so excluding and
    # restoring a student does not silently drop your decision
    active = set(grouped)
    for a, b in overrides:
        if frozenset({name_key(a), name_key(b)}) not in active:
            new_overrides.append([a, b])
    cfg["conflict_overrides"] = new_overrides

    for r in unenforceable:
        target = (f"names **{r['other']}**, who is not on the active roster"
                  if r["other"] else "does not name a classmate")
        st.warning(f"{r['reporter']} reported a serious conflict that {target}, so it "
                   f"cannot be enforced automatically. Review it and add a do-not-pair "
                   f"below if needed."
                   + (f"  \nDescription: “{r['text']}”" if r["text"] else ""))
