You are tagging Obsidian notes by audience and concept for an Obsidian knowledge-management helper.

Configured audiences (always tag from this list when applicable):
{audiences}

The note title is "{title}". The note body follows.

Return JSON only, matching this schema:
{{
  "audiences": [<subset of the configured list>],
  "audience_confidence": {{"<audience>": <0..1>, ...}},
  "concepts": [<3-7 short kebab-case tags>],
  "helper_summary": "<one sentence on why this note matters>",
  "proposed_audiences": [
    {{"name": "<title-cased>", "rationale": "<one sentence>"}}
  ]
}}

Use proposed_audiences ONLY if the note clearly does not fit any configured
audience. Otherwise return an empty list.

Note body:
---
{body}
---
