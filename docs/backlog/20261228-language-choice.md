# Choose between English and Polish

ID: 20261228-language-choice · Status: szkic

- Add a choice of language, English or Polish, to the start screen.
- Suggest the language of the browser at the first visit and remember the choice on the device.
- `web/src/text.ts` holds every visible text and is ready for a second object of the type `Text`. Check also texts outside it: the title and `lang` of the page, and the advice from the [strategy guide](../strategy-guide.md).
- Polish needs three plural forms and names of game components that match the Polish edition.

Do it after or together with [the start screen](20261228-start-screen.md), so that its text is translated once.
