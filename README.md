# Agent Factory

Source repository for the **Agent Factory** Antigravity plugin — a spec-driven multi-agent pipeline (`Spec → Architect → Builder → Reviewer → Tester → Release`) with mandatory human gates for building Rust AI applications on PC.

## Repository Layout

```text
agentfactory/
├── README.md
├── .gitignore
└── plugins/
    └── agent-factory/
        ├── plugin.json
        ├── README.md
        └── skills/agent-factory/
            ├── SKILL.md
            ├── references/
            │   ├── rust_ai_guidelines.md
            │   ├── spec_template.md
            │   ├── telemetry_schema.md
            │   └── prompts/
            └── scripts/
                ├── phase_architect.py
                ├── phase_build_and_test.py
                └── release.ps1
```

## Installing Locally in Antigravity (`plugins.json`)

Register this repository's `plugins/` folder in your global Antigravity config at `%USERPROFILE%\.gemini\config\plugins.json` (Windows) or `~/.gemini/config/plugins.json` (macOS/Linux):

```json
{
  "entries": [
    {
      "path": "D:/workspace/agentfactory/plugins"
    }
  ]
}
```

> **Note:** Make sure no duplicate copy of `agent-factory` exists under `~/.gemini/config/plugins/agent-factory`, since Antigravity drops duplicate plugin names.
