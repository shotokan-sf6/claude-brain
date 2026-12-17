# Test fixtures: synthetic in the repo, real captures only locally

Captures and sf6.db are real players' data and must stay out of the public repos, so automated tests run in two tiers. Synthetic fixtures (a few hand-built frames per analyzer rule, a tiny generated database for migrations and metrics) live in the repo and run anywhere. A local suite runs end to end on a few real captures and skips when they're missing, because some bugs only show on real data, as the Drive Impact lens did on 2026-12-16 (decided 2026-12-17, T-72).
