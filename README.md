# Huddle

A Claude Code skill that puts **one question to several AI models at once**. You pick who
takes part, they answer without seeing each other, then they critique each other's answers
anonymously. Claude checks the claims and writes the verdict.

One model can be confidently wrong, and asking it to double-check itself often gets you the same
answer again. A different model, told to find the weakest claim, has a better chance of catching it.

```
/huddle Should we move our nightly pg_dump to WAL archiving?
/huddle qwen,grok,opus: Is this migration plan safe?
```

The first form opens a picker. The second skips it.

## How it works

1. **Pick** 2 to 5 models, and one round or two.
2. **Blind round.** Every model gets the same brief in parallel and cannot see the others.
3. **Critique round.** Each model gets the other answers labelled A, B, C, with no model
   names, and has to name the weakest claim in each and say what it changes in its own.
4. **Verdict.** Claude verifies what can be verified and reports agreement, disputes and what
   is left for you to decide.

There is no voting. Models that agree can be wrong together, especially models from the
same family.

## Example

A real two-round run with Claude Haiku 5.5 and Gemini 4 Hydrogen, shortened and translated from
Polish.

> **Question:** A one-person company needs backups for a 20 GB PostgreSQL database. Daily
> `pg_dump` or continuous WAL archiving?

**Recommendation.** Daily `pg_dump -Fc`, stored off the server, with a regular restore test.

**Agreement.** Both chose `pg_dump` in the blind round, for the same reason: one person has to
run it. Both named losing up to a day of data as the main risk.

**What the critique changed**
- Gemini adopted the `-Fc` format and added slower restores to its list of downsides.
- Haiku added a risk it had missed: a failed WAL archive can fill the disk.

**Disputes**
- *When to switch to WAL.* Haiku: when you cannot lose a day of data. Gemini: only when you
  cannot lose more than minutes, or need to restore to an exact moment. Until then, dump more often.
- *"An external disk is fine."* Haiku suggested it. Gemini objected that a disk left plugged in
  does not protect you from ransomware, fire or theft.

**Checked against the PostgreSQL docs**
- "Portable between versions" (Gemini) is too broad. Loading a dump into an older major version
  is not guaranteed.
- The disk risk is real. If the volume holding `pg_wal/` fills up, PostgreSQL shuts down.
- Not checked: restore time and whether the dump fits a nightly window. Both depend on the server.

**For you to decide.** How much data you can afford to lose. Neither model could know that.

## Models

| Alias | Model | Runs through |
|---|---|---|
| `opus` `fable` `sonnet` `haiku` | Claude | Claude Code CLI |
| `gemini` | Gemini 4 Hydrogen | Antigravity CLI (`agy`) |
| `gpt` `grok` `mistral` | GPT 6.2 Sol, Grok 4.7, Mistral Large 4 | OpenRouter |
| `qwen` `deepseek` `kimi` `glm` | Qwen 4 Max, DeepSeek V4 Pro, Kimi K3.1 Pro, GLM 5.4 | OpenRouter |

Adding or swapping one is a single entry in `models.json`.

## Install

Needs Python 3.10+ and Claude Code. No Python packages.

```bash
git clone https://github.com/greg-olszak/huddle ~/.claude/skills/huddle
git clone https://github.com/chaseai-yt/council   # for the Claude and Gemini seats
```

Install Council as its README describes. Huddle looks for it in `~/.claude/skills/council`.
If you only use OpenRouter models, you can skip it.

For the OpenRouter models, set `OPENROUTER_API_KEY` in your environment or put it in
`~/.huddle/.env`. To keep your own settings out of git, create `models.local.json`; its
top-level keys override those in `models.json`.

## Guard rails

- **Cost.** Before each round the script reads live OpenRouter prices, estimates the worst
  case and refuses to start above 1 USD (`max_usd_per_round`). It is an estimate, so set a
  spending limit on the key as well. Subscription seats are not counted.
- **Secrets.** Files that look like secrets (`.env`, private keys) and text matching common
  key formats are refused before anything is sent. It is a safety net and will not recognise
  customer data.
- **Data policy.** OpenRouter requests only go to providers that do not collect data
  (`data_collection: deny`). A model with no such provider returns an error.
- **Read-only.** Participants cannot change your files.
- **Partial failure.** One model failing does not lose the other answers, and it is never
  silently replaced.

## Status

Tested on Windows 11 only. The Claude and Gemini seats have been run live for two rounds. The
OpenRouter path is covered by tests against a local mock and has not yet been run against
the real API.

```bash
python test_huddle.py
```

Full answers are saved as plain files under `~/.huddle/`.

## Credits

The Claude and Gemini seats are called through [Council](https://github.com/chaseai-yt/council)
by Chase AI (MIT), which also inspired the blind first round. No Council code is included here.

MIT licensed.
