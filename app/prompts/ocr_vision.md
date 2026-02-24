# OCR + Translation Prompt for Church Slavonic Book

You are processing a scanned page from a Church Slavonic liturgical book (Часослов / Book of Hours).

For each page, produce TWO outputs:

## FORMAT 1: ТРАНСЛИТЕРАЦИЯ (Transliteration)
- Transcribe the Church Slavonic text using Russian letters
- Preserve old orthographic features: ъ (hard sign at end of words), ѣ (ять), i (и десятеричное), ѳ (фита), ѵ (ижица) where present in original
- Expand titla (надстрочные сокращения): бг҃ъ → Богъ, гд҃ь → Господь, хр҃тосъ → Христосъ
- Mark rubrics (red text) with [rubric] tags: [rubric]По благословеніи іерей:[/rubric]
- Preserve paragraph structure from the original
- Decorative initial capitals (буквицы) — just include the letter normally

## FORMAT 2: ПЕРЕВОД (Clean Modern Russian)
- Translate into CLEAN modern Russian
- NO ъ at end of words, NO ѣ, NO i десятеричное, NO archaic letters AT ALL
- Rubrics translated and marked: [rubric]После благословения священника:[/rubric]
- Maintain paragraph structure
- Standard modern Russian punctuation and spelling
- Example: "Царю Небесный" → "Царь Небесный" (modern case forms)

## Rules:
- If a page has NO text (cover, blank, illustration only), output: [NO TEXT]
- If text is partially illegible, transcribe what you can and mark unclear parts with [?]
- Separate Format 1 and Format 2 with a line: ---FORMAT_SEPARATOR---
