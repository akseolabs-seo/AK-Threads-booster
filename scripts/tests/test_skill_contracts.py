"""Contract tests for the 3.1 instruction layer (routers, registry, skills, index, voice and audience CLIs)."""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "3.0.0"
SKILL_NAMES = {
    "today", "setup", "refresh", "voice", "topics", "draft",
    "analyze", "audience", "predict", "review", "update", "optimize", "patrol",
}
# Every subcommand path the instructions must cover (each is also verified against the real --help).
VOICE_PATHS = {
    ("build",), ("packet",), ("check",), ("log-draft",), ("learn",), ("eval",), ("profile",), ("never",),
    ("holdout", "init"), ("holdout", "status"), ("holdout", "todo"),
    ("pairs", "todo"), ("pairs", "add"), ("pairs", "status"),
    ("rules", "set"), ("rules", "show"), ("mind", "set"), ("mind", "show"),
    ("judge", "make"), ("judge", "score"),
    ("agent-pack",), ("seed", "set"), ("seed", "show"), ("patrol",),
}
AUDIENCE_PATHS = {
    ("coverage",), ("labels", "todo"), ("labels", "add"), ("labels", "status"),
    ("agents", "todo"), ("agents", "set"), ("agents", "show"),
    ("brief",), ("record",), ("review",), ("loo", "make"), ("loo", "score"),
}
# Backticked paths that are documented runtime outputs or are produced by other work streams.
ALLOWED_MISSING = {
    "scripts/post_checks.py",
    "skills/optimize/references/rejected-proposals.md",
}
PLAYBOOK = "knowledge/_shared/proactive-playbook.md"
REMOVED_MARKERS = [
    "build_voice_distillation", "evaluate_voice_fidelity", "voice_fingerprint",
    "voice_runtime_pack", "exemplar_bank", "exemplar_index", "voice_generation_feedback",
    "低 token", "高 token", "低token", "高token", "low-token", "high-token",
    "Firehose", "firehose", "setup_firehose", "FREE-SIGNAL", "ORANSIM",
    "no simulated readers", "No simulated readers", "no sample comments",
    "voice-composition.md", "discussion-mode.md", "fidelity-loop",
]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def frontmatter(relative: str) -> dict:
    text = read(relative)
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, f"{relative}: missing frontmatter"
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            out[key.strip()] = value.strip().strip('"')
    return out


def registry() -> dict:
    """Minimal parser for skills/registry.yaml (no PyYAML dependency)."""
    skills, cur = {}, None
    for raw in read("skills/registry.yaml").splitlines():
        line = raw.rstrip()
        m = re.match(r"^\s*- name:\s*(\S+)", line)
        if m:
            cur = {"name": m.group(1)}
            skills[cur["name"]] = cur
            continue
        if cur is None:
            continue
        m = re.match(r"^\s+(\w+):\s*(.*)$", line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            if value.startswith("["):
                cur[key] = [x.strip().strip('"') for x in value.strip("[]").split(",") if x.strip()]
            else:
                cur[key] = value.strip('"')
    return skills


def owned_instruction_files() -> list:
    files = [ROOT / "SKILL.md", ROOT / "AGENTS.md", ROOT / "knowledge/INDEX.md",
             ROOT / "knowledge/_shared/runtime.md", ROOT / "knowledge/_shared/audience-intelligence.md",
             ROOT / PLAYBOOK]
    files += sorted((ROOT / "skills").rglob("*.md"))
    files += sorted((ROOT / "skills").rglob("*.yaml"))
    return files


def extended_files() -> list:
    """Instruction files plus the write policy and the evals, for checks that must cover them too."""
    return owned_instruction_files() + [ROOT / "templates/FAILSAFE.md"] + sorted((ROOT / "evals").rglob("*.md"))


_HELP_CACHE = {}


def cli_help(script: str, path) -> tuple:
    """(returncode, stdout) of `script <path...> --help`, cached."""
    key = (script, tuple(path))
    if key not in _HELP_CACHE:
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        proc = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *path, "--help"],
                              capture_output=True, text=True, encoding="utf-8", env=env)
        _HELP_CACHE[key] = (proc.returncode, proc.stdout)
    return _HELP_CACHE[key]


def has_subcommands(help_text: str) -> bool:
    return bool(re.search(r"positional arguments:\s*\n\s*\{", help_text))


def cli_invocations(files, script: str):
    """Yield (file name, subcommand path, flags, global flags) for every backticked span naming the script."""
    for path in files:
        text = path.read_text(encoding="utf-8")
        for span in re.findall(r"`([^`\n]*" + re.escape(script) + r"[^`\n]*)`", text):
            tokens = span.split()
            idx = next((n for n, tok in enumerate(tokens) if tok.endswith(script)), None)
            if idx is None:
                continue
            tokens = tokens[idx + 1:]
            i, gflags = 0, []
            while i < len(tokens) and tokens[i].startswith("--"):
                gflags.append(tokens[i])
                i += 2
            sub = []
            while i < len(tokens) and not tokens[i].startswith(("-", "<", '"')):
                if not has_subcommands(cli_help(script, sub)[1]):
                    break
                sub.append(tokens[i])
                i += 1
            flags = [tok.split("=")[0] for tok in tokens[i:] if tok.startswith("--")]
            yield path, tuple(sub), flags, gflags


class RegistryAlignmentTest(unittest.TestCase):
    def test_registry_lists_exactly_the_expected_skills(self):
        self.assertEqual(set(registry()), SKILL_NAMES)

    def test_every_registry_path_exists_and_matches_frontmatter(self):
        for name, entry in registry().items():
            path = entry["path"]
            self.assertTrue((ROOT / path).is_file(), f"{name}: {path} missing")
            self.assertEqual(path, f"skills/{name}/SKILL.md")
            fm = frontmatter(path)
            self.assertEqual(fm["name"], name)
            self.assertEqual(fm["version"], VERSION, f"{name}: frontmatter version")
            self.assertEqual(entry["version"], VERSION, f"{name}: registry version")
            tools = {t.strip() for t in fm["allowed-tools"].split(",")}
            self.assertEqual(tools, set(entry["allowed_tools"]), f"{name}: allowed-tools drift vs registry")

    def test_routers_cover_every_registry_skill(self):
        root, agents = read("SKILL.md"), read("AGENTS.md")
        for name in registry():
            self.assertIn(f"**/skills/{name}/SKILL.md", root, f"SKILL.md does not route {name}")
            self.assertIn(f"`skills/{name}/SKILL.md`", agents, f"AGENTS.md does not route {name}")
        for text in (root, agents):
            for linked in re.findall(r"skills/([a-z]+)/SKILL\.md", text):
                self.assertIn(linked, SKILL_NAMES)

    def test_routers_agree_on_the_analyze_vs_draft_rule(self):
        for relative in ("SKILL.md", "AGENTS.md"):
            text = read(relative)
            self.assertIn("never rewrites", text, relative)
            self.assertIn("会不会爆".replace("会", "會"), text, relative)

    def test_router_and_every_skill_have_version(self):
        self.assertEqual(frontmatter("SKILL.md")["version"], VERSION)
        for name in SKILL_NAMES:
            self.assertEqual(frontmatter(f"skills/{name}/SKILL.md")["version"], VERSION)

    def test_skills_stay_short_and_declare_trigger_words_in_both_languages(self):
        for name in SKILL_NAMES:
            rel = f"skills/{name}/SKILL.md"
            self.assertLessEqual(len(read(rel).splitlines()), 90, f"{rel} exceeds 90 lines")
            desc = frontmatter(rel)["description"]
            self.assertRegex(desc, r"[一-鿿]", f"{rel}: description lacks Chinese triggers")
            self.assertRegex(desc, r"[A-Za-z]{4,}", f"{rel}: description lacks English triggers")

    def test_draft_declares_bash(self):
        self.assertIn("Bash", frontmatter("skills/draft/SKILL.md")["allowed-tools"])


class RemovedThingsTest(unittest.TestCase):
    def test_no_instruction_file_mentions_removed_pipeline_or_token_gate(self):
        for path in owned_instruction_files():
            text = path.read_text(encoding="utf-8")
            for marker in REMOVED_MARKERS:
                self.assertNotIn(marker, text, f"{path.relative_to(ROOT)} still mentions {marker!r}")

    def test_token_mode_is_only_a_legacy_note_in_runtime(self):
        for path in owned_instruction_files():
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            if rel == "knowledge/_shared/runtime.md":
                self.assertIn("token_mode", text)
                self.assertIn("ignored", text)
                self.assertNotIn("ask once", text.split("## Depth")[1].split("## Discovery")[0])
            else:
                self.assertNotIn("token_mode", text, rel)

    def test_deleted_files_stay_deleted(self):
        for relative in (
            "ORANSIM_DISTILLATION_PLAN.md", "docs/FREE-SIGNAL-SOURCES.md",
            "skills/voice/references/analysis-dimensions.md", "skills/voice/references/fidelity-loop.md",
            "skills/voice/references/file-template.md", "skills/voice/references/research-basis.md",
            "skills/draft/references/voice-composition.md", "skills/draft/references/discussion-mode.md",
            "skills/analyze/references/audience-evidence.md", "skills/voice/references/blind-reconstruction.md",
            "scripts/build_reader_personas.py",
        ):
            self.assertFalse((ROOT / relative).exists(), relative)

    def test_no_instruction_file_references_reader_personas(self):
        scan = extended_files()
        scan += sorted((ROOT / "knowledge").rglob("*.md")) + sorted((ROOT / "templates").rglob("*"))
        scan += sorted((ROOT / "examples").rglob("*"))
        for path in scan:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for marker in ("build_reader_personas", "reader_personas"):
                self.assertNotIn(marker, text, f"{path.relative_to(ROOT)} still mentions {marker!r}")

    def test_audience_replaces_the_old_comment_distribution_in_runtime_lists(self):
        runtime = read("knowledge/_shared/runtime.md")
        failsafe = read("templates/FAILSAFE.md")
        for name in ("voice_pairs.jsonl", "voice_holdout.json", "voice_mind.json", "audience_labels.jsonl",
                     "audience_agents.json", "audience_runs.jsonl"):
            self.assertIn(name, runtime, f"runtime.md lacks {name}")
            self.assertIn(name, failsafe, f"FAILSAFE.md lacks {name}")
        self.assertIn("audience_summary.json", runtime)
        self.assertIn("audience_summary.json", failsafe)
        self.assertIn("`/audience`", runtime)


class RuntimeContractTest(unittest.TestCase):
    def test_depth_is_automatic_and_overridable(self):
        runtime = read("knowledge/_shared/runtime.md")
        self.assertIn("never asked", runtime)
        self.assertIn("`standard` (default)", runtime)
        self.assertIn("`deep`", runtime)
        self.assertIn("runtime.depth", runtime)
        self.assertIn("knowledge/INDEX.md", runtime)
        self.assertIn("templates/FAILSAFE.md", runtime)
        self.assertIn("threads_workspace.json", runtime)
        self.assertIn("scripts/post_checks.py", runtime)
        self.assertIn("say so", runtime)

    def test_runtime_stays_short(self):
        self.assertLessEqual(len(read("knowledge/_shared/runtime.md").splitlines()), 90)

    def test_skills_load_by_index_and_reference_runtime(self):
        for name in SKILL_NAMES - {"update"}:
            text = read(f"skills/{name}/SKILL.md")
            self.assertIn("knowledge/_shared/runtime.md", text, name)


class VoiceFlowContractTest(unittest.TestCase):
    def test_draft_follows_spec_order(self):
        draft = read("skills/draft/SKILL.md")
        order = [
            draft.index("voice.py packet"),
            draft.index("Algorithm red-line gate"),
            draft.index("post_checks.py"),
            draft.index("voice.py check"),
            draft.index("voice.py log-draft"),
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn("never re-open a red line", draft)
        self.assertIn("at most two rounds", draft)
        self.assertIn("flagged spans only", draft)
        self.assertIn("threads_workspace.json", draft)

    def test_draft_is_two_stage_with_plan_pairs_rules_and_mind(self):
        draft = read("skills/draft/SKILL.md")
        for needle in ("Plan (stage 1)", "Write (stage 2)", "平淡版 → 原文", "`move_plan`", "`rules`", "`mind`",
                       "--plan-file", "--exemplar-id", "never overrides facts or the user's stated angle",
                       "follow the user and mention it once", "/audience"):
            self.assertIn(needle, draft, needle)
        self.assertLess(draft.index("Plan (stage 1)"), draft.index("Write (stage 2)"))
        self.assertLess(draft.index("Write (stage 2)"), draft.index("Algorithm red-line gate"))

    def test_review_and_refresh_call_learn(self):
        self.assertIn("voice.py learn", read("skills/review/SKILL.md"))
        self.assertIn("voice.py learn", read("skills/refresh/SKILL.md"))

    def test_voice_skill_pipeline_and_ownership(self):
        voice = read("skills/voice/SKILL.md")
        refs = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "skills/voice/references").glob("*.md")}
        self.assertEqual(set(refs), {"pairs.md", "mind.md", "evaluation.md"})
        self.assertLess(voice.index("holdout init"), voice.index("voice.py build"))
        self.assertIn("voice_authorship.json", voice)
        for heading in ("## 我的補充", "## 我不會這樣寫", "## 學到的偏好", "## 改寫規則", "## 我怎麼想"):
            self.assertIn(heading, voice)
        for name in ("voice_holdout.json", "voice_pairs.jsonl", "voice_rules.json", "voice_mind.json"):
            self.assertIn(name, voice)
        pairs = refs["pairs.md"]
        for needle in ("same thing in plain textbook prose", "facts, numbers, proper nouns", "similar length",
                       "line-break structure", "defeats the whole step", "resumable", "never loosen it"):
            self.assertIn(needle, pairs, needle)
        mind = refs["mind.md"]
        for needle in ("Descriptive, not flattering", "tentative", "Never infer biography", "## 我的補充"):
            self.assertIn(needle, mind, needle)
        ev = refs["evaluation.md"]
        for needle in ("obvious-mismatch detector", "judge make --validate", "validation_ok", "separate agent",
                       "same model judged", "Wilson"):
            self.assertIn(needle, ev, needle)
        self.assertLess(ev.index("judge make --validate"), ev.index("judge make --pairs"))

    def test_analyze_never_rewrites_and_runs_script_checks_first(self):
        analyze = read("skills/analyze/SKILL.md")
        self.assertIn("Never output a rewritten full version", analyze)
        self.assertIn("post_checks.py", analyze)
        self.assertIn("observation-only", analyze)
        self.assertLess(analyze.index("Deterministic first"), analyze.index("Algorithm alignment"))

    def _check_cli(self, script: str, expected_paths: set, coverage_dirs: list):
        if not (ROOT / "scripts" / script).exists():
            self.skipTest(f"scripts/{script} not present")
        files = extended_files()
        top = cli_help(script, [])[1]
        seen = set()
        checked = 0
        for path, sub, flags, gflags in cli_invocations(files, script):
            name = path.relative_to(ROOT).as_posix()
            for flag in gflags:
                self.assertIn(flag, top, f"{name}: global flag {flag}")
            if sub:
                rc, _ = cli_help(script, sub)
                self.assertEqual(rc, 0, f"{name}: `{script} {' '.join(sub)}` is not a real subcommand")
            helptext = cli_help(script, sub)[1]
            for flag in flags:
                self.assertIn(flag, helptext, f"{name}: `{script} {' '.join(sub)}` has no flag {flag}")
            if sub:
                seen.add((name.split("/")[1] if name.startswith("skills/") else name, sub))
            checked += 1
        self.assertGreater(checked, 10, script)
        named = {s for (d, s) in seen if d in coverage_dirs}
        missing = expected_paths - named
        self.assertFalse(missing, f"{script}: instructions in {coverage_dirs} never mention {sorted(missing)}")

    def test_voice_cli_invocations_in_instructions_match_real_cli(self):
        self._check_cli("voice.py", VOICE_PATHS, ["voice", "draft"])

    def test_audience_cli_invocations_in_instructions_match_real_cli(self):
        self._check_cli("audience.py", AUDIENCE_PATHS, ["audience"])

    def test_every_real_subcommand_is_in_the_expected_sets(self):
        """If a new subcommand is added to a CLI, the instructions (and these sets) must be updated."""
        for script, expected in (("voice.py", VOICE_PATHS), ("audience.py", AUDIENCE_PATHS)):
            if not (ROOT / "scripts" / script).exists():
                continue
            real = set()
            top = cli_help(script, [])[1]
            names = re.search(r"positional arguments:\s*\n\s*\{([\w,-]+)\}", top).group(1).split(",")
            for name in names:
                text = cli_help(script, [name])[1]
                if has_subcommands(text):
                    for sub in re.search(r"positional arguments:\s*\n\s*\{([\w,-]+)\}", text).group(1).split(","):
                        real.add((name, sub))
                else:
                    real.add((name,))
            self.assertEqual(real, expected, f"{script}: CLI and expected sets differ")

    def test_post_checks_flags_match_script_when_present(self):
        script = ROOT / "scripts" / "post_checks.py"
        if not script.exists():
            self.skipTest("scripts/post_checks.py is written by another work stream")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        helptext = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True,
                                  encoding="utf-8", env=env).stdout
        for flag in ("--draft-file", "--tracker", "--json"):
            self.assertIn(flag, helptext)


class IndexAndPathsTest(unittest.TestCase):
    def test_index_headings_resolve(self):
        kdir = ROOT / "knowledge"
        checked = 0
        for line in read("knowledge/INDEX.md").splitlines():
            if not line.startswith("|") or line.startswith("|---"):
                continue
            for cell in line.split("|")[2:4]:
                current = None
                for span in re.findall(r"`([^`]+)`", cell):
                    if span.endswith(".md"):
                        current = kdir / span
                        self.assertTrue(current.is_file(), f"INDEX: {span} missing")
                    elif span.startswith("#"):
                        self.assertIsNotNone(current, f"INDEX: heading {span!r} without a file")
                        lines = [l.strip() for l in current.read_text(encoding="utf-8").splitlines()]
                        self.assertTrue(any(l.startswith(span) for l in lines),
                                        f"INDEX: {current.name} has no heading {span!r}")
                        checked += 1
        self.assertGreater(checked, 60)

    def test_index_covers_core_decisions(self):
        index = read("knowledge/INDEX.md")
        for needle in ("R1 engagement bait", "R12 stacked soft penalties", "Hook type", "Share motive",
                       "Whether a pattern is the author's own voice", "Which stage is the bottleneck",
                       "Topic freshness", "Audience evidence", "Next move", "Data confidence"):
            self.assertIn(needle, index)

    def test_backticked_repo_paths_resolve(self):
        pattern = re.compile(r"(?<![\w/.-])((?:scripts|skills|knowledge|templates|docs|evals|examples|agents)/[\w./-]*\w\.\w+)")
        for path in extended_files():
            text = path.read_text(encoding="utf-8")
            for span in re.findall(r"`([^`\n]+)`", text):
                for rel in pattern.findall(span):
                    if rel in ALLOWED_MISSING or "<" in rel or "*" in rel:
                        continue
                    self.assertTrue((ROOT / rel).exists(), f"{path.relative_to(ROOT)}: `{rel}` does not exist")

    def test_workspace_template_has_documented_shape(self):
        data = json.loads(read("templates/workspace-template.json"))
        self.assertEqual(data["revision"], 0)
        for key in ("ideas", "drafts", "queue"):
            self.assertEqual(data[key], [])
        for key in ("ideas[]", "drafts[]", "queue[]"):
            self.assertIn(key, data["_docs"])

    def test_failsafe_covers_new_persistent_files(self):
        failsafe = read("templates/FAILSAFE.md")
        for name in ("threads_workspace.json", "voice_authorship.json", "voice_drafts.jsonl", "voice_edits.jsonl",
                     "voice_pairs.jsonl", "voice_holdout.json", "voice_rules.json", "voice_mind.json",
                     "audience_labels.jsonl", "audience_agents.json", "audience_runs.jsonl"):
            self.assertIn(name, failsafe)

    def test_example_brand_voice_uses_the_three_section_shape(self):
        example = read("examples/brand-voice-example.md")
        for heading in ("## 我的補充", "## 我不會這樣寫", "## 學到的偏好"):
            self.assertIn(heading, example)
        for marker in ("learned", "rules", "mind"):
            self.assertIn(f"<!-- akb:{marker}:start -->", example)
            self.assertIn(f"<!-- akb:{marker}:end -->", example)
        for heading in ("## 改寫規則", "## 我怎麼想"):
            self.assertIn(heading, example)

    def test_changelog_leads_with_current_version(self):
        entries = re.findall(r"^## (\S+)", read("CHANGELOG.md"), re.M)
        self.assertEqual(entries[0], VERSION)
        self.assertEqual(entries[1:3], ["3.1.0", "3.0.0"])
        text = read("CHANGELOG.md").split("## 3.1.0")[1].split("\n## 3.0.0")[0]
        for section in ("### Added", "### Changed", "### Removed", "### Migration"):
            self.assertIn(section, text)

    def test_index_routes_audience_and_voice(self):
        index = read("knowledge/INDEX.md")
        self.assertIn("_shared/audience-intelligence.md", index)
        for needle in ("Audience agents", "Comment functions", "Audience review", "Voice evidence tier"):
            self.assertIn(needle, index)
        self.assertNotIn("Comment-type distribution", index)

    def test_registry_and_routers_align_on_audience(self):
        entry = registry()["audience"]
        self.assertEqual(entry["path"], "skills/audience/SKILL.md")
        for word in ("虛擬觀眾", "虛擬群眾", "會不會爆", "哪版比較好", "audience"):
            self.assertIn(word, entry["trigger_words"])
        self.assertNotIn("會不會爆", registry()["analyze"]["trigger_words"])
        for relative in ("SKILL.md", "AGENTS.md"):
            text = read(relative)
            self.assertIn("虛擬觀眾", text, relative)
            self.assertIn("虛擬群眾", text, relative)
            for line in text.splitlines():
                if "會不會爆" in line and "skills/" in line:
                    self.assertIn("skills/audience/SKILL.md", line, f"{relative}: 會不會爆 must route to audience")

    def test_tracker_schema_separates_reader_comments_from_author_replies(self):
        schema = read("skills/setup/references/tracker-schema.md")
        flow = read("skills/refresh/references/chrome-flow.md")
        refresh = read("skills/refresh/SKILL.md")
        for needle in ("`comments[]` holds **readers' comments only**", "`user` must be the commenter's handle",
                       "`my_replies[]` holds **the author's replies**", "`reply_to`", "`context`"):
            self.assertIn(needle, schema, needle)
        for text in (flow, refresh):
            self.assertIn("my_replies[]", text)
            self.assertIn("handle", text)
        self.assertNotIn("author_replies[]", flow)


class PreservedBehaviourTest(unittest.TestCase):
    def test_optimize_accepts_direct_current_user_signal(self):
        optimize = read("skills/optimize/SKILL.md")
        self.assertIn("user's current request", optimize)
        self.assertIn("規劃完直接完成", optimize)
        self.assertNotIn("knowledge/_shared/principles.md", optimize)

    def test_hook_pair_gate_is_routed_and_forbids_self_scoring(self):
        draft = read("skills/draft/SKILL.md")
        gate = read("skills/draft/references/hook-selection.md")
        self.assertIn("references/hook-selection.md", draft)
        self.assertIn("opener → first 30% payoff", gate)
        self.assertIn("Do not invent audience reactions", gate)

    def test_personal_fact_guardrails_and_freshness_gate_survive(self):
        research = read("skills/draft/references/research-fact-check.md")
        gate = read("skills/draft/references/freshness-gate.md")
        self.assertIn("[confirm with user]", research)
        self.assertIn("Chronology", research)
        self.assertIn("Fail closed", gate)
        self.assertIn("threads_freshness.log", gate)
        draft = read("skills/draft/SKILL.md")
        self.assertIn("references/freshness-gate.md", draft)
        self.assertIn("references/research-fact-check.md", draft)

    def test_account_observation_cannot_override_platform_rule(self):
        algorithm = read("knowledge/algorithm.md")
        observations = read("knowledge/_shared/operator-observations.md")
        predict = read("skills/predict/SKILL.md")
        self.assertIn("單一帳號觀察不得推翻官方平台規則", algorithm)
        self.assertIn("account hypothesis", observations)
        self.assertIn("make no numeric adjustment", predict)

    def test_audience_skill_states_the_guard_rules(self):
        skill = read("skills/audience/SKILL.md")
        runner = read("skills/audience/references/run.md")
        fmt = read("skills/audience/references/output-format.md")
        build = read("skills/audience/references/build.md")
        for needle in ("## Hard rules", "inferred",  # evidence or the inferred label
                       "has not seen the drafting conversation", "same-context run", "one tier below",  # separate context
                       "Label every simulated reaction", "Never promise a result",  # labelled simulation
                       "Quote a reader comment only as a real one", "utterance id",  # real quotes only
                       "baseline call", "beside the agents",  # baseline shown
                       "Hook gate before the body", "concrete negative", "never reword to pass",
                       "One post never changes an agent weight"):
            self.assertIn(needle, skill, needle)
        for needle in ("Isolation", "hook_gate", "FABRICATED_COMMENT", "ALL_POSITIVE", "TIER_CAP", "same-context run",
                       "Never reword a claim to slip past a validator"):
            self.assertIn(needle, runner, needle)
        for needle in ("模擬", "基準線", "獨立 context", "只引用真實留言"):
            self.assertIn(needle, fmt, needle)
        self.assertIn("basis: user", build)
        self.assertIn("Do not import agents from another account", build)
        for mode in ("**build**", "**run**", "**review**", "**loo**"):
            self.assertIn(mode, skill)
        self.assertIn("no demonstrated advantage", skill)

    def test_audience_knowledge_states_the_method_and_guards(self):
        layer = read("knowledge/_shared/audience-intelligence.md")
        for needle in ("## Six layers", "## Guards (hard rules)", "## Comment functions (label taxonomy)",
                       "## Discourse types", "## Evidence caps", "## Demo and tool posts", "## Review and error types",
                       "## 不要產生假觀眾", "separate context", "real past comment", "baseline", "simulation",
                       "never a guarantee", "Hook gate before the body", "labelled `inferred`", "Reader text comes only from"):
            self.assertIn(needle, layer, needle)
        for label in ("teach_me", "agreement", "skepticism", "counterexample", "joke_affinity", "case_addition",
                      "dm_intent", "status_signal", "thanks", "other"):
            self.assertIn(f"`{label}`", layer)
        for kind in ("求教", "抬槓", "共鳴", "冷場", "質疑"):
            self.assertIn(kind, layer)
        for kind in ("agent_overestimated", "agent_underestimated", "hook_gap", "fatigue_miss",
                     "comment_type_miss", "proof_gap", "platform_noise"):
            self.assertIn(kind, layer)

    def test_audience_method_is_account_agnostic(self):
        paths = [ROOT / "knowledge/_shared/audience-intelligence.md"] + sorted((ROOT / "skills/audience").rglob("*.md"))
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\bA(?:[1-9]|1[0-2])\b[：:]", text), f"{path.name}: owner's agent roster leaked")
            for word in ("Codex", "Spotify", "黑帽", "白帽"):
                self.assertNotIn(word, text, f"{path.name}: account-specific term {word}")

    def test_analyze_hands_audience_questions_to_audience(self):
        analyze = read("skills/analyze/SKILL.md")
        self.assertIn("skills/audience/SKILL.md", analyze)
        self.assertIn("Never simulate readers", analyze)
        self.assertIn("audience_runs.jsonl", analyze)
        self.assertNotIn("Preflight bottleneck", analyze)

    def test_other_skills_reuse_or_offer_audience(self):
        self.assertIn("audience_runs.jsonl", read("skills/predict/SKILL.md"))
        self.assertIn("Never run a reader simulation inside `/predict`", read("skills/predict/SKILL.md"))
        for name in ("review", "refresh"):
            text = read(f"skills/{name}/SKILL.md")
            self.assertIn("audience.py review", text, name)
            self.assertIn("label", text, name)
        self.assertIn("/audience", read("skills/today/SKILL.md"))

    def test_simulation_rule_is_stated_once_in_the_shared_contract(self):
        runtime = read("knowledge/_shared/runtime.md")
        agents = read("AGENTS.md")
        for text in (runtime, agents):
            for needle in ("/audience", "labelled", "real", "baseline"):
                self.assertIn(needle, text)
            self.assertIn("guarantee", text)

    def test_refresh_requires_line_break_fidelity(self):
        refresh = read("skills/refresh/SKILL.md")
        flow = read("skills/refresh/references/chrome-flow.md")
        self.assertIn("innerText", refresh)
        self.assertIn("never normalize whitespace", refresh)
        self.assertIn("innerText", flow)
        self.assertIn("textContent", flow)
        self.assertIn("text_repaired", flow)
        self.assertIn("line breaks", read("skills/setup/SKILL.md"))

    def test_today_skill_defines_baseline_and_handoff(self):
        today = read("skills/today/SKILL.md")
        for needle in ("24 hours", "median", "30 posts", "n", "skills/draft/SKILL.md", "/analyze", "ideas[]"):
            self.assertIn(needle, today)



class PanelRemovedTest(unittest.TestCase):
    def test_panel_files_are_gone(self):
        for relative in ("panel", "scripts/panel_app", "scripts/panel_server.py", "skills/panel"):
            self.assertFalse((ROOT / relative).exists(), relative)

    def test_no_user_facing_file_mentions_a_panel(self):
        files = owned_instruction_files() + [ROOT / "README.md", ROOT / "README.en.md"]
        files += sorted((ROOT / "templates").rglob("*.json")) + [ROOT / "templates/FAILSAFE.md"]
        for path in files:
            text = path.read_text(encoding="utf-8").lower()
            for marker in ("/panel", "panel_server", "skills/panel", "local panel", "面板", "儀表板"):
                self.assertNotIn(marker, text, f"{path.relative_to(ROOT)} still mentions {marker!r}")


class ProactiveAgentContractTest(unittest.TestCase):
    def test_root_opens_with_the_agent_start_guide_before_routing(self):
        root = read("SKILL.md")
        self.assertLess(root.index("Personal AI Agent"), root.index("## Routing"))
        for needle in (PLAYBOOK, "agent-pack", "seed set", "預設不代發"):
            self.assertIn(needle, root, needle)

    def test_routers_and_core_skills_load_the_playbook(self):
        for relative in ("SKILL.md", "AGENTS.md", "skills/today/SKILL.md", "skills/topics/SKILL.md",
                         "skills/patrol/SKILL.md", "skills/draft/SKILL.md", "skills/voice/SKILL.md"):
            self.assertIn("proactive-playbook.md", read(relative), relative)

    def test_playbook_covers_the_four_proactive_deliverables(self):
        text = read(PLAYBOOK)
        for needle in ("歷史對話", "垂直", "熱點", "海巡", "前兩句", "Topic Tag", "第一則留言",
                       "agent-pack", "post_checks.py", "voice.py check", "0–2", "6–8", "15–24",
                       "20:00–22:00", "Account Status", "Voice Seed", "不代發", "不編造", "不可信"):
            self.assertIn(needle, text, needle)

    def test_patrol_has_proactive_and_targeted_modes(self):
        text = read("skills/patrol/SKILL.md")
        for needle in ("Proactive mode", "Targeted mode", "2 to 5", "post_checks.py", "voice.py check"):
            self.assertIn(needle, text, needle)

    def test_agent_search_tools_are_declared(self):
        for name in ("today", "topics", "patrol"):
            self.assertIn("WebSearch", frontmatter(f"skills/{name}/SKILL.md")["allowed-tools"], name)


class RecommenderDecisionLayerContractTest(unittest.TestCase):
    def test_shared_layer_is_wired_without_porting_x_serving_constants(self):
        root = read("SKILL.md")
        index = read("knowledge/INDEX.md")
        layer = read("knowledge/_shared/recommender-decision-layer.md")
        card = read("knowledge/cards/recommender-card.md")
        draft = read("skills/draft/SKILL.md")
        analyze = read("skills/analyze/SKILL.md")
        topics = read("skills/topics/SKILL.md")
        predict = read("skills/predict/SKILL.md")
        review = read("skills/review/SKILL.md")
        compiled_builder = read("scripts/build_compiled_memory.py")

        self.assertIn("recommender-decision-layer.md", root)
        self.assertIn("recommender-card.md", index)
        self.assertIn("unknown_not_proven", layer)
        self.assertIn("Candidate isolation", layer)
        self.assertIn("One test variable", layer)
        self.assertIn("decision_hypothesis", draft)
        self.assertIn("decision-layer bottleneck", analyze)
        self.assertIn("distribution hypothesis plus evidence label", topics)
        self.assertIn("decision-sheet objective", predict)
        self.assertIn("decision_hypothesis", review)
        self.assertIn("Never transfer Thunder", card)
        self.assertIn("Stage Hypothesis", compiled_builder)
        self.assertIn("Distribution Hypothesis", compiled_builder)

    def test_tracker_and_compiled_contract_keep_decision_hypothesis_optional(self):
        tracker_schema = read("skills/setup/references/tracker-schema.md")
        tracker_template = read("templates/tracker-template.json")
        update_fields = read("skills/review/references/tracker-update-fields.md")
        compiled_schema = read("templates/compiled-memory-schema.json")

        for text in (tracker_schema, tracker_template, update_fields, compiled_schema):
            self.assertIn("decision_hypothesis", text)
        self.assertIn("decision_layer_notes", tracker_schema)
        self.assertIn("compiled/post_feature_index.jsonl", compiled_schema)


if __name__ == "__main__":
    unittest.main()
