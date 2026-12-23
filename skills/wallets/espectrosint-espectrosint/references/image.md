# Photo or video

Work on the original file when you can. Ask the user how they got it: messaging apps and social networks strip metadata and recompress.

Don't identify a stranger from their face, and don't run face recognition. Identify the scene, the source of the image, and the claim that comes with it. If the photo shows a private person's home, or the request is to find where someone is, read [scope.md](scope.md) first.

## Order of work

1. **Metadata.** `exiftool FILE` if installed. On a Mac, `mdls FILE` shows the date, camera and coordinates. Look at the capture date, GPS, device and software. All of it can be edited, and none of it proves anything alone. No metadata is normal.
2. **Reverse search.** Find the oldest copy. This settles most "is it real" questions: the picture is genuine and from another event.
3. **Read the scene.**
4. **Verify the place** on a map or street imagery.
5. **Date it.**

## Reverse search

Engines disagree, so use at least two. They need a browser; a script gets a page with no results in it.

| Engine | Good for |
|---|---|
| Google Lens | Objects, shops, landmarks, text in the picture |
| Yandex Images | Buildings, landscapes, places in Eastern Europe and Asia |
| Bing Visual Search | A second opinion, products |
| TinEye | The oldest copy, sorted by date. Exact copies only |

Search the whole picture, then crop to the single most distinctive thing. Flip it horizontally if nothing matches; reposters mirror images. For video, extract still frames: `ffmpeg -i FILE -vf fps=1 frame%03d.jpg`.

Without a browser, you can still search in words. Describe the scene as a stock library would caption it, add `wallpaper` or `stock photo`, and compare what comes back: a picture sent as someone's own is often a stock photo or a wallpaper that ships with a phone or computer. Then ask the user to run the reverse search, and say it is the test that settles the origin.

"No matches" means those engines haven't indexed it. A similar picture isn't the same picture: open the page and compare details.

## Reading the scene

List what you see before you say where it is. Then rank by how much each narrows the map:

- **Readable text:** shop names, street signs, phone numbers, web addresses, bus routes. Search the exact words. One phone number can end the work.
- **Rules of the country:** side of the road, plate format, road-line colours, sign shapes, sockets, bollards, utility poles.
- **Landscape and buildings:** ridge lines, coast, roof shapes, towers, bridges, rail lines.
- **Plants, clothes, weather:** they exclude places better than they find them.

Combine two things that are rarely together, such as a tram line beside a river under a specific bridge, and search [Overpass Turbo](https://overpass-turbo.eu) for that pair.

State the place as `confirmed` only when at least three fixed features line up with satellite or street imagery from a matching angle, and nothing that should be visible is missing. Your own impression of a photo is a `candidate`, however sure it feels. A candidate can still be specific: name the region, coast or road it most resembles, say how sure you are, and what in the picture made you think so. "Looks like the west coast of Ireland, near Galway, about 60% sure" gives the user something to compare; "not Spain" doesn't. Give the coordinates and list the features that matched.

## Dating it

- An upload date is the latest it can be. Some platforms put the time in the post's ID; the formulas are in [username.md](username.md).
- Construction, shop signs, posters and road works narrow the range when compared with dated street imagery.
- Shadows give the time if you know the place. The sun's height is `atan(object height / shadow length)`, and it sits opposite the shadow. Compare with [SunCalc](https://www.suncalc.org). Two dates in a year share the same sun path.
- Check the claimed weather against records for that place and day.

## Altered or generated

Check in this order: an older version found by reverse search, [Content Credentials](https://contentcredentials.org/verify), shadows and reflections that contradict each other, garbled text in signs, repeated patterns, impossible joints between objects. Credentials are absent from most real photos.

AI-image detectors make mistakes in both directions, and more on compressed images. Report a detector's result as one clue with its name. If the origin can't be found, write "origin not established".
