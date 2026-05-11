# Optional Media Router Specification

## Goal

Turn creative briefs into prompt packs and optionally send them to local or free media generation tools.

## Scope

M13 is optional. The analytics product must work without it.

## Supported output types

- image prompt pack,
- video prompt pack,
- storyboard,
- shot list,
- ComfyUI workflow payload,
- asset metadata.

## ComfyUI connector

MVP connector should:

- accept a prompt pack,
- create a generation job,
- optionally POST to a configured ComfyUI endpoint,
- store job ID and output paths,
- not require ComfyUI for tests.

## Prompt pack fields

```json
{
  "brief_id": "string",
  "style": "string",
  "aspect_ratio": "string",
  "shots": [
    {
      "shot_number": 1,
      "goal": "string",
      "image_prompt": "string",
      "video_prompt": "string",
      "negative_prompt": "string",
      "duration_seconds": 4,
      "evidence_item_ids": ["string"]
    }
  ],
  "claim_guardrails": ["string"]
}
```

## Not in scope

- guaranteed character consistency,
- full video editing timeline,
- avatar training,
- commercial rights management.
