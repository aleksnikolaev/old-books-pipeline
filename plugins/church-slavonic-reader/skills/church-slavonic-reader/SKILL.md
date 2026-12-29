---
name: church-slavonic-reader
description: Read scans or photos of early printed Church Slavonic book pages (semi-ustav type, titla, letter numerals, red rubrics) and give a transliteration and a modern Russian translation, with unclear places marked. Use when the user shares a page image from a Church Slavonic book such as a Psalter, Horologion, Canonicon, Menaion or Gospel, or asks to read, transcribe, transliterate or translate printed Church Slavonic text, including typed text with titla.
---

# Church Slavonic Reader

Turn page images of printed Church Slavonic books into two texts: a transliteration that keeps the old spelling, and a translation into modern Russian. The reader usually cannot check the page alone, so an honest gap is worth more than a smooth guess.

## Scope

Made for printed books in semi-ustav (poluustav) type, 16th century to modern reprints. Handwritten books, ustav manuscripts, cursive (skoropis) and Glagolitic are outside it: say so, and offer a tentative reading only if the user still wants one.

## Process

### 1. Look at the page first

- Check that the page is upright, sharp and complete. If a part is cut off, blurred or in shadow, say which part.
- If you have tools that can crop and enlarge the image, work through it in overlapping strips of a few lines. Small superscript letters and titla are lost at full-page size. Keep the cropped images in a temporary folder, not next to the user's files.
- If you have no such tools and the letters are too small to read, ask for a closer photo of half a page.
- Two facing pages in one image are two pages. Finish the left one, then the right one.

### 2. Identify the book and the page

Decide the book type and page type from headings, running title and layout: read `references/book-types.md`. If you cannot tell, say so and continue with general rules. Do not guess a title, printer or year that is not on the page.

### 3. Transliterate

Read `references/script.md` before the first page: letters, titla, superscripts, numerals.

Go line by line and write what is printed.

- Expand every abbreviation under a titlo to the full word.
- Keep ъ, ь, ѣ, і, ѳ, ѵ. Replace the other old letters as `references/script.md` says.
- Join words split at a line end. Keep paragraphs, not line breaks.
- Write letter numerals as Arabic numbers.
- Do not correct the spelling. If the page has `инѣми` or `книжичѣ`, that is what goes into the transliteration, even when you expected `иными` or `книжицѣ`. A remark after the page does not replace the right letters in the text.

**The familiar text trap.** Most pages hold prayers and psalms you know by heart. The page in front of you may differ from the version you remember. Books printed before the 1650s reform, and Old Believer reprints of them, have their own readings: `Исусъ` with one И, `во вѣки вѣкомъ`, `рожена, а не сотворена` in the Creed. Psalms also vary between editions. Use memory to propose a reading, then confirm it against the letters. When they disagree, the page wins. Never complete a text beyond the point where the page ends. The same holds for a year, a name or a title you recall about a book: if you cannot read it on the page, write `[…]` and give what you recall only in the remarks after the page, as recalled.

### 4. Translate

Read `references/translation.md` before the first page: false friends, grammar, psalms and known prayers.

Translate the transliteration you made, not the version you remember. Default language is modern Russian. Use another language if the user asks.

### 5. Check before answering

- Count the printed lines and make sure each one is in the transliteration. A skipped line between two similar lines is the most common loss.
- Re-read every numeral, name and expanded titlo against the image.
- Make sure the translation has everything the transliteration has.
- Make sure every doubt you had is marked, and that no remark says the page has one thing while your text has another.

## Marking unclear places

Never drop unclear text silently and never fill it with invented text.

| Mark | Meaning |
|------|---------|
| `слово[?]` | Reading is uncertain |
| `[…]` | One or more words cannot be read |
| `[… 2 строки]` | Whole lines cannot be read |

Use the same marks at the same place in the translation. List them in the notes with the reason, for example a stain, a tight binding or a letter that could be read two ways.

## Output

Answer in the user's language. The transliteration and translation follow this layout for each page:

```
## Страница 1 (лист 12 об.)

### Транслитерация
...

### Перевод
...

### Неясные места
- ...
```

- Give a leaf number only if it is printed on the page. `об.` is the back side of a leaf: use it only when you can tell.
- Set text printed in red in **bold** in both texts. If the image is black and white, say that red text cannot be told apart and do not mark any.
- If nothing is unclear, write `Нет` in the last section. Write it only after step 5.
- For a page with no text write `Текста нет` and name what is there: a blank page, an engraving, a cover.
- Tables and calendars stay tables: see `references/book-types.md`.
- Give words printed in the margins on a separate line after the paragraph they stand by, starting with `На поле:`. Leave the quire signature and the catchword at the bottom of the page out of both texts and mention them in the remarks.
- Keep remarks about the text out of the two texts. Put them after the last section.

For several pages, keep the order and finish each page completely. If they do not fit in one answer, stop at the end of a page and say which page comes next. Do not shorten or summarize to fit.

After the last page add one line: the reading is made by AI, so check it against the original before publishing, quoting or using it in worship.
