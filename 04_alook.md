# Alook review for TrialRun practice

From the team repository root, run the local tests with step 05. They generate
`alook-review.md` with scripted checkout results. To rebuild the note from a
downloaded sandbox report, run `python 04_alook.py --daytona` in the activated
environment. This replaces the local note. No messages are sent automatically.

For an autonomous run, use the dashboard ID with python 04_alook.py --run RUN_ID. The note omits credentials, session IDs and screenshots.

## Start Alook

On the prepared Windows laptop, use the local installation in PowerShell.

    $env:Path = "$(Resolve-Path .venv\node);$env:Path"
    .\.venv\alook\node_modules\.bin\alook-app.cmd onboard

On another machine with Node.js 22.12 or newer, use `npx @alook/app@0.1.104 onboard`.
Follow the sign-in prompts and open the address printed by the CLI.

## Manual handoff

Review the note, then share only its contents with your team in Alook. Keep
`.env`, keys and other local files private. Ask which SQLite evidence distinguishes
the two guest purchases. Record the actual reply before claiming a completed review.
