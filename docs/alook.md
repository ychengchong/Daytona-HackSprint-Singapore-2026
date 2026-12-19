# Alook handoff

TrialRun prepares local review material. A teammate must review it and configure any external agent or channel separately.

- Run `python -m scripts.alook` after the offline suite to summarise the scripted browser checks.
- Use `python -m scripts.alook --daytona` for a downloaded remote smoke report or `python -m scripts.alook --run RUN_ID` for a finished dashboard comparison.
- Read `exports/alook-review.md` before sharing. The note excludes keys, run identifiers and screenshots. Keep the raw files private.
- Run `python -m trialrun.promises.check alook` to print suggested Promise Keeper instructions. Review them first. A configured agent following those instructions would run a live check that can consume credits.

The optional workshop client used Node.js and `npx @alook/app@0.1.104 onboard`. This is separate from the application dependencies. Sign-in, agent execution and message delivery were not verified during release testing.
