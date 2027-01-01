# The book of his things

[The maps](map.md) · [Trades](trades.md) · [The setting](setting.md) · [Work and money in the story](../story/work.md)

Clothes, arms, things, the day, work, debts, skills, trade and the chest stand on the leaves of one small book. **E** is evidence, **R** reconstruction from what is named beside it, **C** something we decided. The numbers in brackets name the sources at the end, seen on 31 December 2026.

`python tools/book/bind.py` draws all of it anew: the leaf, a picture for each thing, the letters. Nothing is copied: no picture of an old book, no font and no photograph is part of it. The menus stand on a leaf of their own and the [loading screens](loading.md) on a wide sheet, which `python tools/book/sheets.py` draws. **C** Nobody of 1368 needed either.

## Why a man who cannot read has a book

- **E** An almanac of the second half of the fourteenth century, English, in Latin and Middle English, is made of six pieces of parchment for people who worked the land, with coloured drawings (1). Each piece is folded and lay in a leather pouch, and in one table the signs of the zodiac are drawn and not named (2). A study dates it after 1389 (3). We know all this from the catalogue and from search results, for the pages did not open.
- **E** The Exchequer marked its chests and baskets with drawn signs and put the same signs into the margins of its lists, so that a clerk could find a chest again. The catalogue describes them for the calendar that Bishop Stapledon had made (4).
- **C** That a man of Wharram has such a book, and that somebody drew his own things into it. His money and his debts he would have had in his head and on sticks.
- **R** So the picture carries each line, and the words stand beside it for whoever plays.

## The leaf

| What | How it is drawn | Grade |
| --- | --- | --- |
| Skin | the same as that of the maps, see [the maps](map.md) | **R** |
| Fold and thread | one sheet on another, folded and sewn through the fold with linen thread. Sewing through the fold of a gathering is recorded, and so are gatherings held by twisted strips before they were bound (5, 6) | **R** |
| Pricks and lines | small holes at the outer edges, and lines of lead between them (7) | **E** |
| Two bands with a red wash | the frame of the maps | **R** |
| Sums on the right, the name of the account at the head | an account of a reeve of 1424 from Westmorland has its heading with the name, short words for each part and the sums after them (8) | **E** for that roll, **R** for ours |
| Signs along the top by which one finds a leaf | after the signs of the Exchequer. That they stand on tabs is ours | **C** |
| A hand that points | readers drew such hands into margins from the twelfth to the eighteenth century (9) | **E** the form, **C** its place here |
| A small red cross for what is settled | | **C** |

## The hands

- **R** Headings and names are in the hand of the maps.
- **C** All the rest is in a rounder hand: upright d, one bowl to the g, a stroke over the i, letters that do not touch. Handbooks tell of a rounded kind of the book hand, with curved feet, beside the formal one, and of the cursive one that most English books and accounts had by then (10). Ours is rounder and wider than any of them, so that one can read it from afar.
- **C** Figures as we write them, spaces between all words, and today's spelling. An account of the time has Roman figures.
- **R** Large first letters are blue with thin red lines, as on the maps.

## Coins

| Coin | What is drawn | Grade |
| --- | --- | --- |
| Groat, halfgroat | the king's head from the front with a crown, in a ring, letters round the edge. A groat of 1361 to 1369 is 27 mm wide (11) | **E** |
| Penny, halfpenny | the same without shoulders. 18 mm and 15 mm (12) | **E** |
| Farthing | the same, smaller still | **E** the coin, **C** its size |
| Noble, half noble | the king in his ship with sword and quartered shield (17) | **E** |
| Quarter noble | the quartered shield alone, in gold | **E** the form, **C** its colours, for the coin has none |

They lie in the purse as many as there are, up to six of a kind. A price is shown in the fewest coins.

## Tallies

- **E** The amount was cut across a squared stick, mostly of hazel, and the stick was split lengthwise, so that each side had the same cuts. The longer half stayed with whoever had given the money (13).
- **E** For the Exchequer a shilling was a cut a little narrower than that for a pound, which was as wide as a swollen barleycorn, and a penny was a cut that took no wood away (13). The stick in our picture has three shillings and four pence.
- **E** One of the late thirteenth century from Milk Street in London is of alder or hazel and 53 mm long, broken. Another from Hampshire, of the thirteenth or fourteenth, records a debt between two people (14).
- **C** That a skill is told by cuts on a stick, one for each of its twenty levels, with those in red that he has.

## The day

- **R** The hours follow the sun, as everywhere in the game. The arc shows its way, with a larger dot for each hour, and the red ones are gone.
- **E** Calendars had the great feasts in red ink, from which we have the red-letter day (15). Here the days are red on which nobody works, Sundays with them. The list of feasts is that of [the story](../story/work.md).
- **C** Two weeks in a row of squares. Calendars of the time have one line for each day, and a letter instead of the day of the week.

## The things

- **R** Each picture follows the thing itself as the game has it, and the pages on [clothes](people.md), [armour](armour.md), [swords](long-sword.md), [herbs](herbs.md) and [trades](trades.md) say where that comes from. Tools and work in the fields are drawn in the margins of the Luttrell Psalter, about 1325 to 1340 (16), as flat and as simple as here.
- **C** Swords are broader than they were, so that one tells them apart when they are small.
- **C** Holes, patches, rust and nicks show how worn a thing is. A thing in poor repair has three of them, one in bad repair six.
- **C** People are known by what they have on their heads: hood, coif, hat, veil, the shaven crown of a priest.

## When there is a new thing

A new kind in `assets/life/things` needs a picture in `tools/book/goods.py`, and a test of the game says so. Many goods are drawn already that nobody sells yet (`tools/book/signs.py`): a kind of the same name finds its picture by itself. For a trade, a task or a job `assets/book/signs.json` names the picture. Until then a tied sack stands for it.

## Sources

1. Bodleian Library, MS. Rawl. D. 939, "Agricultural and prognostic almanac in six pieces". Known from a search result. <https://medieval.bodleian.ox.ac.uk/catalog/manuscript_8474>
2. The same, section 5. Known from a search result. <https://www.cabinet.ox.ac.uk/node/5715>
3. M. McNamee on almanacs that fold. Known from a search result.
4. The National Archives, E 36/268, "Bishop Stapelton's Calendar". Known from a search result. <https://discovery.nationalarchives.gov.uk/details/r/C4248202>
5. "Medieval bindings", University of Nottingham, on sewing through the fold. Known from a search result. <https://www.nottingham.ac.uk/manuscriptsandspecialcollections/researchguidance/medievalbooks/binding.aspx>
6. J. P. Gumbert, "The tacketed quire", *Scriptorium*, 2011. Known from a search result.
7. "Laying out the text", University of Nottingham. Known from a search result. <https://nottingham.ac.uk/manuscriptsandspecialcollections/researchguidance/medievalbooks/layingoutthetext.aspx>
8. Account of Thomas Skayfe, reeve of Brough Sowerby, 1424 to 1425, Lancaster University. <https://www.lancaster.ac.uk/fass/projects/manorialrecords/gallery/account.htm>
9. "Manicule", Wikipedia. Known from a search result. <https://en.wikipedia.org/wiki/Manicule>
10. "Handwriting styles", University of Nottingham. Known from a search result. <https://nottingham.ac.uk/manuscriptsandspecialcollections/researchguidance/medievaldocuments/handwritingstyles.aspx>
11. "1 Groat, Edward III, 4th issue; Treaty period". Known from a search result. <https://en.numista.com/50521>
12. Fitzwilliam Museum, a penny and a halfpenny of Edward III. Known from a search result. <https://data.fitzmuseum.cam.ac.uk/id/object/241231>
13. "Tally stick", Wikipedia, with the measures of the Dialogue concerning the Exchequer. <https://en.wikipedia.org/wiki/Tally_stick>
14. London Museum, tally stick from Milk Street, and Hampshire Cultural Trust, tally stick from Preston Candover. Known from search results. <https://www.londonmuseum.org.uk/collections/v/object-372215/tallystick>
15. "Book of Hours: calendar", Fitzwilliam Museum. Known from a search result. <https://www.fitzmuseum.cam.ac.uk/illuminated/manuscript/discover/book-of-hours/theme/calendar-155>
16. British Library, Add MS 42130, the Luttrell Psalter, ff. 169v to 174v. Known from a search result. <https://en.wikipedia.org/wiki/Luttrell_Psalter>
17. "Edward III noble, fourth coinage, treaty period", Royal Mint and Baldwin. Known from a search result. <https://www.baldwin.co.uk/product/edward-iii-1327-77-noble-fourth-coinage-treaty-period-london-issued-between-1361-69>
