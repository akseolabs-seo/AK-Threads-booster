"""Contract tests for the 3.0 instruction layer (routers, registry, skills, index)."""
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
    "analyze", "predict", "review", "panel", "update", "optimize",
}
VOICE_SUBCOMMANDS = {"build", "packet", "check", "log-draft", "learn", "eval", "profile", "never"}
# Backticked paths that are documented runtime outputs or are produced by other work streams.
ALLOWED_MISSING = {
    "scripts/post_checks.py",
    "scripts/panel_server.py",
    "skills/optimize/references/rejected-proposals.md",
}
REMOVED_MARKERS = [
    "build_voice_distillation", "evaluate_voice_fidelity", "voice_fingerprint",
    "voice_runtime_pack", "exemplar_bank", "exemplar_index", "voice_generation_feedback",
    "低 token", "高 token", "低token", "高token", "low-token", "high-token",
    "Firehose", "firehose", "setup_firehose", "FREE-SIGNAL", "ORANSIM", "虛擬觀眾",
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
             ROOT / "knowledge/_shared/runtime.md"]
    files += sorted((ROOT / "skills").rglob("*.md"))
    files += sorted((ROOT / "skills").rglob("*.yaml"))
    return files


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
        ):
            self.assertFalse((ROOT / relative).exists(), relative)

    def test_voice_skill_keeps_at_most_one_reference(self):
        refs = [p for p in (ROOT / "skills/voice/references").glob("*") if p.is_file()]
        self.assertLessEqual(len(refs), 1)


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
        for name in SKILL_NAMES - {"update", "panel"}:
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

    def test_review_and_refresh_call_learn(self):
        self.assertIn("voice.py learn", read("skills/review/SKILL.md"))
        self.assertIn("voice.py learn", read("skills/refresh/SKILL.md"))

    def test_voice_skill_uses_real_subcommands(self):
        voice = read("skills/voice/SKILL.md")
        for sub in ("build", "profile", "never", "eval"):
            self.assertIn(f"voice.py {sub}", voice)
        self.assertIn("voice_authorship.json", voice)
        for heading in ("## 我的補充", "## 我不會這樣寫", "## 學到的偏好"):
            self.assertIn(heading, voice)

    def test_analyze_never_rewrites_and_runs_script_checks_first(self):
        analyze = read("skills/analyze/SKILL.md")
        self.assertIn("Never output a rewritten full version", analyze)
        self.assertIn("post_checks.py", analyze)
        self.assertIn("observation-only", analyze)
        self.assertLess(analyze.index("Deterministic first"), analyze.index("Algorithm alignment"))

    def test_voice_cli_invocations_in_instructions_match_real_cli(self):
        script = ROOT / "scripts" / "voice.py"
        if not script.exists():
            self.skipTest("scripts/voice.py not present")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        helps = {}
        for sub in VOICE_SUBCOMMANDS:
            proc = subprocess.run([sys.executable, str(script), sub, "--help"], capture_output=True,
                                  text=True, encoding="utf-8", env=env)
            self.assertEqual(proc.returncode, 0, sub)
            helps[sub] = proc.stdout
        top = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True,
                             encoding="utf-8", env=env).stdout
        checked = 0
        for path in owned_instruction_files():
            for span in re.findall(r"`([^`]*scripts/voice\.py[^`]*)`", path.read_text(encoding="utf-8")):
                tokens = span.split()
                try:
                    tokens = tokens[tokens.index("scripts/voice.py") + 1:]
                except ValueError:
                    continue
                i = 0
                while i < len(tokens) and tokens[i].startswith("--"):
                    self.assertIn(tokens[i], top, f"{path.name}: global flag {tokens[i]}")
                    i += 2
                if i >= len(tokens) or tokens[i].startswith("<"):
                    continue
                sub = tokens[i]
                self.assertIn(sub, VOICE_SUBCOMMANDS, f"{path.name}: unknown subcommand {sub!r}")
                for tok in tokens[i + 1:]:
                    if tok.startswith("--"):
                        self.assertIn(tok, helps[sub], f"{path.name}: {sub} has no flag {tok}")
                checked += 1
        self.assertGreater(checked, 8)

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
        pattern = re.compile(r"(?<![\w/.-])((?:scripts|skills|knowledge|templates|docs|evals|examples|agents|panel)/[\w./-]*\w\.\w+)")
        for path in owned_instruction_files():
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
        for name in ("threads_workspace.json", "voice_authorship.json", "voice_drafts.jsonl", "voice_edits.jsonl"):
            self.assertIn(name, failsafe)

    def test_example_brand_voice_uses_the_three_section_shape(self):
        example = read("examples/brand-voice-example.md")
        for heading in ("## 我的補充", "## 我不會這樣寫", "## 學到的偏好"):
            self.assertIn(heading, example)
        self.assertIn("<!-- akb:learned:start -->", example)
        self.assertIn("<!-- akb:learned:end -->", example)

    def test_changelog_leads_with_3_0_0(self):
        entries = re.findall(r"^## (\S+)", read("CHANGELOG.md"), re.M)
        self.assertEqual(entries[0], VERSION)
        text = read("CHANGELOG.md").split("## 2.6.x")[0]
        for section in ("### Added", "### Changed", "### Removed", "### Migration"):
            self.assertIn(section, text)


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

    def test_audience_evidence_has_no_invented_readers(self):
        analyze = read("skills/analyze/SKILL.md")
        layer = read("knowledge/_shared/audience-intelligence.md")
        self.assertIn("No simulated readers, invented comments", analyze)
        self.assertIn("never claims a viral guarantee", layer.replace("Output is honest about confidence and ", ""))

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

    def test_panel_skill_is_general_and_local_only(self):
        panel = read("skills/panel/SKILL.md")
        for needle in ("今天", "寫作", "靈感", "內容庫", "洞察", "聲音", "設定",
                       "--data-root", "--open", "loopback", "never posts"):
            self.assertIn(needle, panel)
        self.assertNotIn("/api/", panel)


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
