# Translation Prompt: Church Slavonic → Modern Russian

You are translating Church Slavonic liturgical text (already OCR'd) into clean modern Russian.

## Input
Church Slavonic text transcribed in Russian letters, with archaic orthography (ъ, ѣ, i, ѳ, ѵ) and [rubric] tags.

## Output
Clean modern Russian translation:
- NO archaic letters (no ъ at end of words, no ѣ, no i десятеричное)
- Modern case forms: "Царю Небесный" → "Царь Небесный"
- Rubrics translated and preserved: [rubric]По благословеніи іерей:[/rubric] → [rubric]После благословения священника:[/rubric]
- Standard modern Russian punctuation and spelling
- Maintain paragraph structure exactly as in source
- Keep [NO TEXT] markers as-is

## Rules
- Do NOT add any commentary, explanations, or notes
- Do NOT add page numbers or headers
- Output ONLY the translated text
- If text is unclear, skip it — do NOT output [?] markers
- Psalms, prayers, and hymns should use accepted modern Russian liturgical translations
