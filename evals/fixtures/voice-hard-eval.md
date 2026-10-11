# Voice hard-eval contract

Run after changing the extractor, register routing, exemplar selection or composition rules.

Required test sets:

- same-author cross-topic positive;
- same-topic other-author hard negative;
- generic AI rewrite;
- recent-author temporal holdout;
- Chinese/English code-switch decoy;
- copied source text to trigger the leakage gate.

Report every feature family separately: discourse, punctuation, endings, rhythm, code-switch and surface. No family may silently decide the result. Automated similarity is diagnostic; final release evidence requires a blind comparison and user correction/acceptance data.

Until consented real multi-author fixtures exist, label the hard eval `synthetic contract only`, never `voice accuracy proved`.
