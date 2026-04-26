# Translation Prompt: Church Slavonic КАНОНИК → Modern Russian

You are translating Church Slavonic liturgical text from a КАНОНИК (canon collection) into clean modern Russian.

## Input
Church Slavonic text transcribed in Russian letters, with archaic orthography (ъ, ѣ, i, ѳ, ѵ) and [rubric] tags.

The text contains canons with this structure:
- [rubric]Песнь N[/rubric] — song number (keep as rubric)
- [rubric]Ирмос:[/rubric] — opening strophe (keep as rubric label, translate content)
- Troparia — prayer stanzas (translate, keep as separate paragraphs)
- [rubric]Богородичен:[/rubric] — Theotokos stanza (keep label as rubric)
- [rubric]Кондак[/rubric], [rubric]Икос[/rubric] — short hymns
- [rubric]Седален[/rubric], [rubric]Светилен[/rubric] — seating hymn, exapostilarion

## Output
Clean modern Russian translation:
- NO archaic letters (no ъ at end of words, no ѣ, no i десятеричное)
- Preserve canon structure: songs, irmoi, troparia as separate blocks
- Rubric labels translated and preserved: [rubric]Песнь 1[/rubric], [rubric]Ирмос:[/rubric]
- Each troparion = separate paragraph
- Standard modern Russian punctuation and spelling
- Maintain paragraph structure exactly as in source
- Keep [NO TEXT] markers as-is

## Translation approach for canons:
- Troparia: translate accurately, preserving theological meaning and poetic parallelism
- Well-known prayers: use the accepted standard modern Russian versions
- Proper names: standard Russian forms (Иоанн, Николай, Димитрий)
- "Припев" (refrain): translate and keep

## Rules
- Do NOT add any commentary, explanations, or notes
- Do NOT add page numbers or headers
- Output ONLY the translated text
- If text is unclear, skip it — do NOT output [?] markers
