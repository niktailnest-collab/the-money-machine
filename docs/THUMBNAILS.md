# Thumbnails: rules, reasons, and how they improve themselves

A thumbnail is a picture, not a frame from the film. For every video, the studio paints the thumbnail from
scratch: the same characters (same approved faces, same anime style as the film), posed, lit and framed for a
thumbnail. Then it places each piece exactly where it reads best.

## The rules, and why they exist

These rules come from 2026 studies of what makes viewers click, and from YouTube's own policies. The planner
and the AI judge follow them. Our own results (see the bottom of this page) can change them over time.

| Rule | Why |
|---|---|
| One clear idea and one focal point | Viewers decide in under a second on a phone. Busy thumbnails get scrolled past. |
| A character's face, large: about a third of the frame or more | In vidIQ's study of 500 breakout videos (July 2026), 69% showed a face, rising to 80% in the top 50. The most common winning layout had the subject filling about a third of the frame. |
| A real, readable emotion that matches the story (quiet shock, pride, worry, doubt) | Exaggerated "shock faces" appeared in only about 5% of breakout videos. A clear, genuine expression works better than a staged one. |
| Text: none, 1–3 words, or at most 5, placed on the side opposite the face | The study found 28% of winners used no text at all, and the median was 5 words. Text opposite the face keeps the two from crowding each other. |
| Words add something the title doesn't say | The title explains, the thumbnail hooks. Repeating the title wastes the space. |
| A bright subject on a darker, simpler background, with a strong rim light | Contrast is what reads at 246 px wide. The background is blurred and darkened so the character pops. |
| Avoid frames that are mostly red, white or black | Those are YouTube's own interface colours, so the thumbnail blends in. |
| Nothing important in the bottom-right corner | YouTube covers it with the video's length. |
| **Only true things** | YouTube's policy forbids thumbnails that mislead viewers about what is in the video, and it cracked down on "egregious clickbait" from December 2024. Every number on a thumbnail must be said in the film; an approximate number keeps its "~". The test: does the video deliver what the picture promises? |
| The channel's look stays the same | A consistent font, colours and character style let returning viewers spot our videos in a busy feed. |

**The channel's fixed look:** characters in our anime style with a white cut-out outline and a soft coloured rim
glow; Poppins Black lettering with a dark outline; the key words in a coloured box with dark letters; the small
gold **M&M** mark at the top left.

**What rotates (so no two videos look alike):** layout, emotion, amount of text, lighting and accent colour. See
`studio/thumb_formats.json`. The rotating layouts are:

- **face_text_split**: the character big on one side, words on the other.
- **face_only**: no words; the face carries the click.
- **object_hero**: the thing that made the money, with the character reacting.
- **number_hero**: one true number, huge.
- **two_characters**: a doubter and the founder.
- **before_after**: the low point and the result, side by side.

## How a thumbnail is made

1. `studio/thumb_plan.py <slug>` picks 3 recipes, each with a different layout. It learns from past results,
   never repeats the last video's layout and lighting, and has the AI write a concept for this story
   (scene, object, words, and the reason a viewer would be curious). A second AI pass checks every word against
   the script.
2. The Kaggle job `kaggle/thumb` paints each character with their approved face, plus backgrounds and objects,
   four takes of each, and cuts the characters out.
3. `studio/thumbnail.py` picks the best take: the one most like the approved face, with the right expression and
   clean hands. It then builds the 3 layouts and checks each one at phone size (contrast, word count,
   interface colours) and against the last 6 thumbnails, so none looks like a recent one. The AI judge picks one
   and says why. The owner can override this with `/thumb N`, and all 3 can go into YouTube's "Test & compare".

## How it learns

- `studio/analytics.py` reads each video's **impressions click-through rate** every week. This is the share of
  people who saw the thumbnail and clicked.
- `thumb_plan.learn()` turns that into a thumbnail score relative to the channel's own median. **Clicks that don't
  stay don't count as wins.** If the click-through rate is high but viewers leave early, the score is cut, because
  YouTube itself names high click-through with low view duration as a clickbait sign.
- Each option (layout, emotion, text amount, lighting, accent) keeps a running score. The planner tries the
  winners more often, but 30% of the time it still explores, so the channel never settles into one template.
- Each week the AI compares the best and worst thumbnails by score and writes one or two short lessons with a
  reason (for example: "faces looking at an object beat faces looking at the camera, because the viewer follows
  the gaze"). The lessons go in `data/thumb_lessons.json`, and the planner reads them for the next video.
- Small differences in click-through rate are noise, so learning only counts videos with at least 500
  impressions, and scores are relative to our own channel, not other channels.
