# Church Slavonic Reader

Church Slavonic Reader is a Claude plugin that reads scans and photos of old printed Church Slavonic books and returns a transliteration and a translation into modern Russian. It is for collectors, genealogists, historians, students and anyone who has an old Cyrillic book and cannot read it.

Плагин для Claude: перевод с церковнославянского на современный русский по фото или скану страницы старопечатной книги.

Attach a page image and ask Claude to read it. The skill gives Claude rules for semi-ustav letters, shortened words under titla, numbers written as letters, red rubrics, and the structure of canons, calendars and Paschal tables. Places that cannot be read are marked in the text and listed after it.

## Example result

Part of a page from the Apostol printed by Ivan Fyodorov in Lviv in 1574:

![Lines from a page of the 1574 Lviv Apostol in Church Slavonic type](assets/apostol-1574.jpg)

**Transliteration**

> въспитанъ же въ градѣ семъ. при ногу Гамаліилову. наказанъ извѣстно отеческому закону. ревнитель сыи Божіи якоже вси вы есте днесь. иже сеи путь гонихъ даже до смерти, вяжа и предая в темницу мужа же и жены. якоже і архіереи свидѣтельствуетъ ми. и вси старцы.

**Translation**

> …воспитан же в этом городе, при ногах Гамалиила, тщательно наставлен в отеческом законе, будучи ревнителем Божиим, как и все вы ныне. Я гнал этот путь даже до смерти, связывая и предавая в темницу и мужчин, и женщин, как и первосвященник свидетельствует обо мне, и все старейшины.

This is an unedited part of the plugin's answer. Image: Library of Congress, World Digital Library, [item 2021666578](https://www.loc.gov/item/2021666578/).

## Example requests

Attach a page image to each of these:

- "Read this page from an old Psalter: give me the transliteration and a modern Russian translation."
- "These are four pages of a Canonicon. Transliterate and translate them in order, and list every place you are not sure about."
- "This is a title page. Who printed the book, where and in what year?"
- "Turn this calendar page into a table: day, saint, modern Russian."
- "Переведи эту страницу с церковнославянского на современный русский."

## Questions

**How do I translate a Church Slavonic page from a photo?** Install the plugin, attach the photo to a conversation with Claude and ask for a transliteration and translation.

**Can it read letters used as numbers and dates from the Creation of the World?** Yes. Letter numerals become ordinary numbers, and years are converted to the modern count.

**Does it translate into English?** The default is modern Russian. Ask for English or another language in your request.

**Can it read handwritten manuscripts?** No, it is made for printed books.

**Is the result accurate enough to quote?** Check it against the page first. The reading is made by AI and can contain mistakes.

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

## Author

Built by [Alex Nikolaev, NIKSOFT](https://github.com/aleksnikolaev). NIKSOFT builds AI tools for documents and business processes.

## Disclaimer

This is an independent project. It is not affiliated with or endorsed by Anthropic or any church.

## License

MIT
