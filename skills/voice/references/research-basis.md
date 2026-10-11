# Brand Voice Research Basis

Use for module maintenance and deep methodology audits, not routine `/draft` runs.

## What the evidence supports

- Fine-grained lexical, syntactic and surface controls are more useful than coarse labels such as formal/casual: [Alhafni et al., 2024](https://aclanthology.org/2024.personalize-1.8/).
- Historical user documents help personalization, but retrieval should be calibrated by downstream generation quality rather than topic similarity alone: [Pearl, Mysore et al., 2024](https://aclanthology.org/2024.customnlp4u-1.16/).
- A two-stage author writing sheet → generation rule pipeline can beat a non-personalized baseline, but still needs human validation: [Ashok Kumar et al., 2025](https://aclanthology.org/2025.ijcnlp-long.82/).
- Few-shot imitation remains weak for nuanced informal authors; evaluation should combine authorship attribution/verification, explicit style matching and AI detection rather than one score: [Wang et al., 2025](https://aclanthology.org/2025.findings-emnlp.532/).
- PEFT can align lexical/syntactic/surface style but creates model/storage requirements this portable skill does not have: [Liu et al., 2024](https://aclanthology.org/2024.inlg-main.34/).

## Engineering translation

1. Separate cross-topic voice core, topic vocabulary and context registers.
2. Keep deterministic provenance and distributions; LLM interpretation comes second.
3. Retrieve a small diverse set by register/style/format first, topic second.
4. Treat user correction pairs and acceptance as stronger evidence than extractor frequency.
5. Use holdouts and hard same-topic impostors. Calibrate thresholds on consented data.

## Boundaries

This implementation is a rule-based proxy, not Pearl's learned retriever, a PEFT model, or proof of authorship. "Perfect voice capture" is not a supported claim. The release claim is limited to verified extraction contracts and synthetic hard-case ranking until consented real holdouts and blind user preference tests exist.
