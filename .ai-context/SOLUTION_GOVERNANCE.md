# TurboAI - Solution Governance

## Identity
- DefaultChangeLogPath: `Documentation/`

## Active Plan
- File: `.ai-context/Piano-Multi-Task.md`
- Alias: GeminiBridge

## ContextBundler Output Configuration
- `ContextBundler_output_base64: false`
- Precedenza di risoluzione: Env `TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64` > questo valore di governance > default `false`.
- Missing setting defaults to `false`.

## Documentation & Changelog Policy Override (plan-executor.md §4)

- plan-executor §4 ("Product documentation and changelogs must remain free of AI, prompt and agentic workflow references") does NOT apply to the TurboAI solution itself.
- Rationale: TurboAI is an AI-orchestration framework; documenting its own multi-agent dogfooding workflow (e.g. Changelog "Folclore" sections) is legitimate product history, not incidental AI-tooling noise.
- Scope: this override is local to TurboAI's own documentation/changelog. plan-executor §4 remains the default rule for every client solution built using TurboAI - it is NOT edited or weakened by this note.

## versione-turbo-ai: nel front-matter del file Readme.md in .ai-context (o .turbo-ai) bisogna allineare la versione quando si cambia nel Documentation/Changelog.md

se si ha una Unreleased si prende la ultima versione, la si incrementa e si mette un alpha temporaneamente
  
