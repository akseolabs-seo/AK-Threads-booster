import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class RuntimeContractTest(unittest.TestCase):
    def test_low_token_maps_to_lite_and_on_demand_cards(self):
        runtime = read("knowledge/_shared/runtime.md")
        draft = read("skills/draft/SKILL.md")
        self.assertIn('runtime.depth = "lite"', runtime)
        self.assertIn("do not preload the whole rule stack", draft)


class OptimizeContractTest(unittest.TestCase):
    def test_direct_current_user_signal_can_drive_approved_batch(self):
        optimize = read("skills/optimize/SKILL.md")
        self.assertIn("user's current request", optimize)
        self.assertIn("規劃完直接完成", optimize)
        self.assertNotIn("knowledge/_shared/principles.md", optimize)


class HookContractTest(unittest.TestCase):
    def test_hook_pair_gate_is_routed_and_forbids_self_scoring(self):
        draft = read("skills/draft/SKILL.md")
        gate = read("skills/draft/references/hook-selection.md")
        self.assertIn("references/hook-selection.md", draft)
        self.assertIn("opener → first 30% payoff", gate)
        self.assertIn("Do not invent audience reactions", gate)


class VoiceLearningContractTest(unittest.TestCase):
    def test_explicit_corrections_are_pairs_not_auto_rules(self):
        draft = read("skills/draft/SKILL.md")
        composition = read("skills/draft/references/voice-composition.md")
        self.assertIn("voice_corrections.jsonl", draft)
        self.assertIn("They do not become a general rule automatically", composition)


class AlgorithmAuthorityContractTest(unittest.TestCase):
    def test_account_observation_cannot_override_platform_rule(self):
        algorithm = read("knowledge/algorithm.md")
        observations = read("knowledge/_shared/operator-observations.md")
        predict = read("skills/predict/SKILL.md")
        self.assertIn("單一帳號觀察不得推翻官方平台規則", algorithm)
        self.assertIn("account hypothesis", observations)
        self.assertIn("make no numeric adjustment", predict)


class RecommenderDecisionLayerContractTest(unittest.TestCase):
    def test_shared_layer_is_wired_without_porting_x_serving_constants(self):
        root = read("SKILL.md")
        runtime = read("knowledge/_shared/runtime.md")
        layer = read("knowledge/_shared/recommender-decision-layer.md")
        card = read("knowledge/cards/recommender-card.md")
        draft = read("skills/draft/SKILL.md")
        analyze = read("skills/analyze/SKILL.md")
        topics = read("skills/topics/SKILL.md")
        predict = read("skills/predict/SKILL.md")
        review = read("skills/review/SKILL.md")
        compiled_builder = read("scripts/build_compiled_memory.py")

        self.assertIn("recommender-decision-layer.md", root)
        self.assertIn("recommender-card.md", runtime)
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
