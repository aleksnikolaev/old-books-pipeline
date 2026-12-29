# Church Slavonic Reader

Reads scans and photos of early printed Church Slavonic books. For each page you get a transliteration that keeps the old spelling and a translation into modern Russian.

Attach a page image and ask Claude to read it. The skill gives Claude rules for semi-ustav letters, shortened words under titla, numbers written as letters, red rubrics, and the structure of canons, calendars and Paschal tables.

Places that cannot be read are marked in the text and listed after it. They are not skipped and not filled with a guess.

## Examples

Attach a page image to each of these:

- "Read this page from an old Psalter: give me the transliteration and a modern Russian translation."
- "These are four pages of a Canonicon. Transliterate and translate them in order, and list every place you are not sure about."
- "This is a title page. Who printed the book, where and in what year?"
- "Turn this calendar page into a table: day, saint, modern Russian."

## For a good result

- Photograph one page at a time, straight from above, in even light, so that the small letters above the lines are sharp.
- If a page is large or the type is small, send it in two halves.
- Color images are better: red text shows the structure of the page.

## Limits

- Made for printed books. Handwritten manuscripts, cursive and Glagolitic are not supported.
- The reading is made by AI and can contain mistakes, also in places that are not marked. Prayers and psalms are a special risk: the model knows them by heart and may write the familiar version instead of the printed one. Check the text against the page before you publish it, quote it or use it in worship.

## Troubleshooting

- **The skill does not start.** Begin a new conversation after installing and mention "Church Slavonic" in your request.
- **Many places are marked as unclear.** Send a closer and sharper photo of that part of the page.
- **Red text is not in bold.** The image is probably black and white. Send a color one.
- **A long book stops halfway.** Ask to continue from the page where it stopped.

## Installation from GitHub

In a terminal:

```bash
claude plugin marketplace add https://github.com/aleksnikolaev/old-books-pipeline.git
claude plugin install church-slavonic-reader@old-books-pipeline
```

## What is inside

One skill: written instructions and three reference files. There are no scripts, hooks or MCP servers. The plugin does not collect data or send it anywhere: see the [privacy policy](https://github.com/aleksnikolaev/old-books-pipeline/blob/main/plugins/church-slavonic-reader/PRIVACY.md).

## Support

Report problems in [GitHub issues](https://github.com/aleksnikolaev/old-books-pipeline/issues).

## Disclaimer

This is an independent project. It is not affiliated with or endorsed by Anthropic or any church.

## License

MIT
