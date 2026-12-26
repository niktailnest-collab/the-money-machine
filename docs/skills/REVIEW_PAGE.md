# Skill: the owner's review page (site/index.html)

The page is used on a phone, in a minute, by one person who decides whether a film goes public. Selected and adapted from Vercel's Web
Interface Guidelines (MIT, github.com/vercel-labs/web-interface-guidelines); left out: everything about React, Next.js, deployment and
large apps, because this is one plain HTML file. `tests/test_site.py` checks the rules marked *.

1. **Never say something is fine when it isn't known.*** If the status can't be loaded, the page says so.
2. **Every step has plain words.*** A new step in the conductor gets a line in `STEP`; a code like `doc_paint` never reaches the owner.
3. **Nothing irreversible on one tap.*** Dropping a film or Short asks first.
4. **Real buttons.*** Anything that can be tapped is a `<button>`, at least 44 px high, with a name (`aria-label` if it shows only a sign).
5. **Nothing jumps.*** Videos and pictures have their shape before they load.
6. **Typed words are never lost:** no refresh and no leaving while a note is half written.
7. **Readable outside in the sun:** text contrast at least 4.5 : 1, text fields at least 16 px (else iPhones zoom in).
8. **Zooming stays possible;*** focus is always visible; no movement for people who switched movement off.
9. **Long names wrap,** empty lists say that they are empty, times are shown in the owner's own time.
10. **A message says what to do next,** not only what went wrong.

For the text on the films only this was taken over: curly quotes and apostrophes, a real "…", and a number parted from its unit only when there is no better place.
