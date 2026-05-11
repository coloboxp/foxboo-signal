# M11 CLI

## Goal

Expose deterministic terminal commands for users and agents.

## Deliverables

- Typer CLI.
- project commands.
- import commands.
- collect commands.
- analyze commands.
- report commands.
- health command.

## Example commands

```bash
foxboo-signal project create "Portable espresso" --category "coffee gear" --country US
foxboo-signal import csv PROJECT_ID ./reviews.csv --source amazon_reviews
foxboo-signal analyze PROJECT_ID
foxboo-signal report niche PROJECT_ID --out reports/niche.md
foxboo-signal health
```

## Acceptance criteria

- CLI can run MVP workflow.
- CLI supports `--json` output.
- CLI errors are clear.
