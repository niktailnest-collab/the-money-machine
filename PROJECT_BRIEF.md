# Money & Machines: Project Brief for Claude Code

*Owner: a non-programmer. Language of the channel: English. Audience: global. Read this whole file before writing any code, and keep it in the repo as `PROJECT_BRIEF.md`.*

## 1. Mission

Build a cloud-run animated YouTube studio for the channel **Money & Machines**. The owner gives a prompt or approves a topic, and the system produces finished, high-quality, original animated videos. The owner reviews them and approves before upload.

The channel must have a real chance to succeed. That means strong topics, excellent storytelling, consistent visual style, accurate facts, clean licensing and no mass-produced feel. Treat quality as more important than speed or volume. Do the work as carefully as possible, and never pretend something works when it has not been tested.

## 2. How to work with the owner

- The owner is **not a programmer**. Explain everything in simple words. Give exact steps for anything they must do (create an account, paste a key, click a button).
- Ask only for decisions or credentials that are truly needed. Never ask them to paste secrets into chat or source code. Keys go into GitHub Secrets or a local `.env` file that is git-ignored.
- **Budget is zero.** Never activate, sign up for, or add any paid service without the owner's written permission in chat. If something is not possible at zero cost, say exactly why and propose the cheapest working alternative before implementing.
- Be honest. Do not claim a stage is complete until it has been run and tested for real. Say clearly what was tested and what was not.
- Work in small stages. After each stage, show a short summary, what the owner should check, and what comes next.

## 3. Channel concept

**Content pillars**

1. Million-dollar and billion-dollar business stories told as animated documentaries (how companies were built, why they failed, clever business models).
2. New AI tools, updates and practical tutorials, as Shorts first and longer videos later.

**Target output (the owner reduced the volume so quality can be high)**

- 5 YouTube Shorts per week (30 to 60 seconds, 9:16).
- 2 long documentaries per month, each researched, written and polished to a very high standard (start at 5 to 8 minutes, grow to 8 to 12 minutes once the pipeline is stable).
- Shorts may be cut from documentaries or made from independently researched AI-tool topics.

**Style: one fixed look for every video**

**Hybrid animation: expressive 2D cartoon characters acting inside rich, depth-filled 3D-style environments.** Original 2D characters with real facial expressions and body acting are placed in stylized sets (offices, factories, streets, boardrooms, cities) that have depth, lighting and smooth cinematic camera moves. The result must feel like a real animated story with characters acting out events, **not a charts-and-text explainer video.** A short chart or number graphic is allowed only as a brief insert inside an animated scene.

Lock a style guide in `style/style_guide.md` and never drift from it: colour palette, fonts, character design rules (proportions, outline, shading), the expression set, environment style, lighting looks, camera rules, transition set, caption style, intro and outro. Every video must look like it came from the same studio, and the animation quality must be high.

## 4. Hard constraints and honest limits

Plan around these from day one. Verify each against current official documentation before relying on it, because free tiers and policies change.

1. **Zero recurring cost.** Use open-source software and free tiers only.
2. **No dependence on the owner's laptop for production.** The laptop is only for building and testing with Claude Code. Weekly production runs in the cloud.
3. **Rendering on GitHub Actions (free).** Free standard runners are CPU only, with a per-job time limit (about 6 hours) and free minutes that are unlimited only for public repositories. Therefore:
   - Use a public repo. Keep all secrets in GitHub Secrets. Never commit keys, tokens, cookies or private data.
   - 2D characters are cheap to render, so only the environments need heavy rendering. Render each environment once as layered plates (background, middle, foreground) and reuse them across scenes and videos, with new camera moves and lighting tweaks.
   - Use Blender's CPU-friendly settings (EEVEE if it works headless on CPU in CI, otherwise Cycles with very low samples and denoising). Render at 720p and animate at 12 to 24 fps as the style guide decides.
   - Split long videos into scene chunks rendered in parallel (matrix jobs), then join with FFmpeg.
   - Store large outputs as workflow artifacts or release assets, not in git history.
   - Fallback if CI is too slow: Kaggle free GPU notebook, or Google Colab free, rendering on demand. Document the trade-offs.
4. **YouTube upload limit.** Videos uploaded through the YouTube Data API from an unverified Google Cloud project are restricted to private. Build the upload code, but the realistic first flow is: system produces the final video, thumbnail, title, description and tags, then sends them to the owner on Telegram. The owner publishes manually if the API is restricted. Auto-publish is an optional setting that only activates after Google's audit approves the project. Also follow YouTube's quota limits.
5. **No cloud GPU, no paid APIs, no per-video AI generation fees.**
6. **Honesty about success.** Nobody can guarantee views or growth. Your job is to maximise quality and give the channel the best chance.

## 5. System architecture

Prefer the simplest design that works at zero cost.

- **Orchestration:** GitHub Actions workflows (scheduled weekly with cron, plus manual `workflow_dispatch`) running Python. Use n8n only if a free, always-on host is genuinely available. Otherwise skip it. Recommend the simpler option and explain why.
- **Control from phone:** a Telegram bot is the main interface. Commands: generate this week's content, make a documentary about a topic, make six AI Shorts, show progress, approve, reject, show history. The bot can trigger GitHub workflows through the GitHub API with a fine-grained token stored as a secret.
- **Dashboard:** a simple mobile-friendly static page (GitHub Pages) that reads status JSON files from the repo (production progress, preview links, approval state, publishing history). Approve and reject can go through Telegram buttons if a static page cannot write safely.
- **State:** JSON or SQLite files committed to a separate `data` branch, or release assets. Keep a record of every video: topic, sources, scripts, assets used with licences, render logs, approval state, YouTube link.
- **Failure recovery:** every pipeline step is idempotent and resumable. Save intermediate files. Retry with backoff. On failure, notify via Telegram with a clear one-line reason and the log link.

Suggested repo layout:

```
the-money-machine/
  PROJECT_BRIEF.md
  README.md
  style/            style guide, palettes, fonts, caption templates
  agents/           research, script, storyboard, qa
  characters/       original 2D character parts, rigs, expression sets, character sheets
  environments/     Blender scene builder, environment plates, props
  animation/        body and face acting, lip sync, camera moves
  compositor/       layers characters over environment plates
  assets/           licensed assets plus LICENSES.csv ledger
  audio/            voice, music, sound effects handling
  editor/           FFmpeg assembly, subtitles, thumbnails
  publish/          YouTube upload and metadata
  bot/              Telegram bot
  dashboard/        static mobile dashboard
  .github/workflows/
  tests/
  docs/             install, deploy, costs, troubleshooting
```

## 6. Modules

### A. Research agent

- Find business stories and new AI tool launches from free, reliable sources: official company filings and investor pages, reputable news RSS feeds, Wikipedia (as a starting point only), company blogs, Hacker News, official AI-lab blogs and changelogs.
- For every factual claim, store the source URL, the quote or figure, the date and a confidence note.
- Verify every financial figure with at least two independent sources, or one primary source (filing, official statement). Record the currency and year. Flag anything unverified.
- Never present rumours, estimates or disputed numbers as facts. Use careful wording ("reported to be", "according to the company's 2023 filing").
- Avoid defamation: for living people and companies, stick to documented, sourced facts and neutral wording.

### B. Topic selection (this decides whether the channel works)

Each week, produce a ranked shortlist of 5 topics with a one-line reason each and send it to the owner on Telegram to pick. Score topics on:

- Curiosity gap and a surprising core fact or twist.
- Strong human story with a clear arc (rise, mistake, turning point, result).
- Search and browse demand (use free signals: Google Trends, YouTube autocomplete, Reddit and Hacker News activity).
- Enough reliable sources to verify the story.
- Not already covered by the channel, and a fresh angle compared with existing popular videos.
- Safe to cover (no unproven accusations, no sensitive content, no unlicensed material needed).
- Fit for animation (can be shown with characters and places).

Keep a topic history so the channel does not repeat itself. Mix evergreen business stories with timely AI-tool topics.

**Topic chat (the owner stays in control of topics):**

- Each week, and any time the owner sends "topics", the bot sends a ranked list of 5 to 10 ideas on Telegram. Each idea has a one-line hook, why it should work, and how well it can be verified. Buttons: Pick, Skip, More like this.
- The owner can steer in plain words, for example "more AI tools", "only failures and comebacks", "something about fashion brands", "companies from India" or "nothing about crypto". The research agent searches again with that guidance and sends a new list.
- The owner can type any topic of their own. The agent checks that reliable sources exist, says clearly whether the story can be verified, and suggests close alternatives if it cannot.
- The agent remembers what the owner picked and skipped, and adjusts future lists. It never repeats a topic already covered.
- Limits: free API quotas apply, so a new list can take a few minutes. A topic without reliable sources is flagged with the reason, not silently hidden.

### C. Scriptwriting agent (storytelling must be excellent)

Use the free Gemini API tier (and Groq as a backup) with a multi-pass process: outline, draft, critique, rewrite, fact-check, polish. Do not accept the first draft.

Documentary scripts must have:

- A hook in the first 5 to 10 seconds that makes a promise or raises a question, with no slow intro or channel greeting.
- A clear narrative arc and an open loop that pays off near the end. Use concrete scenes, people, numbers and stakes. Explain the business model in plain words with one simple analogy.
- Pacing: a new visual or story beat every few seconds, and a short re-hook around the middle.
- A confident, human narrator voice with varied sentence length. No filler phrases, no repeated patterns across videos, no generic AI-sounding language.
- A strong ending with a takeaway and a natural reason to watch the next video.

Shorts scripts: a hook in the first 2 seconds, one idea, under 150 words, a loop-friendly ending.

Output also a **scene-by-scene storyboard** as JSON: scene id, narration text, duration, location, characters, actions, camera shot, mood, props, on-screen text, sound cues and the source IDs backing each claim.

### D. Characters, environments and animation (hybrid 2D + 3D)

- **Characters:** a small cast of **original** 2D characters designed for this channel, built from layered parts (head, hair, eyes, eyebrows, mouth shapes, torso, arms, hands, legs) as vector art created in code (SVG). Original art means no licence worries. Never copy or trace existing characters or another creator's art style. Keep a character sheet for each character in the repo.
- **Variation:** swappable clothing, colours, hair and accessories so a few rigs can play many different people. Support several characters in one scene.
- **Expressions (a priority):** a full expression set (neutral, happy, surprised, worried, angry, proud, thinking, laughing) built from eye, eyebrow and mouth swaps, plus blinks and head turns.
- **Body acting:** walking, standing, sitting, pointing, gesturing, reacting and handing over objects, with eased timing, anticipation and settle so motion feels alive, not stiff. Add idle motion such as breathing and small sways.
- **Lip sync:** mouth shapes driven by the word-level timestamps from the voice track.
- **Environments:** stylized sets (office, factory, street, boardroom, garage, city skyline, server room and more) built with Blender and Python from CC0 assets (Poly Haven, Kenney, Quaternius, ambientCG). Render them with depth and lighting as layered plates so the camera can move through them. Reuse and re-light plates to save render time.
- **Camera and compositing:** a fixed set of cinematic shots (wide, medium, close-up, push-in, slow pan, gentle parallax) with eased moves. Place the character layers over the environment plates using a Python compositor or Blender, whichever Stage 0 proves faster and better looking.
- **Lighting and finish:** one or two fixed lighting looks, soft shadows under characters, and subtle colour grading, the same in every video.
- **Render budget:** run a benchmark in Stage 0 and report the real render time per minute of video on CPU runners. Tune settings from that result.
- Record every asset and its licence in the ledger.

### E. Voice

- Use open-source, CPU-friendly TTS such as Kokoro or Piper. Check the licence of the exact model and voice used, because some voices have restrictions. Record the licence in the ledger.
- Narrator voice plus a small set of character voices. Tune pacing and pauses for storytelling. Normalise loudness.
- Produce word-level timestamps for caption sync and mouth movement.

### F. Editing

- FFmpeg (and Python) assemble scenes, add transitions, background music, sound effects and burned-in animated subtitles in the fixed caption style.
- Music and sound effects must be CC0 or otherwise commercially safe and not requiring attribution unless the attribution is automatically added to the description. Record every file and licence in `assets/LICENSES.csv`.
- Export 16:9 for long videos and 9:16 for Shorts. Generate thumbnails (consistent template, readable at small size, a strong single idea) from rendered frames.
- Normalise audio to a standard loudness, duck music under narration.

### G. Publishing

- YouTube Data API v3 with OAuth. For every long video and every Short, generate and upload the **title, description, tags, hashtags, chapters, playlist and thumbnail** together with the video.
- **Titles:** generate 5 candidates and score them on clarity, curiosity and honesty (the title must match the video, with no misleading clickbait). Use the best one and keep the others in the record for manual testing in YouTube Studio.
- **Descriptions:** a strong first two lines, a short summary, chapters (from the storyboard timestamps), sources and credits, a few relevant hashtags, and the "not financial advice" line where relevant.
- **Thumbnails, long videos:** 1280x720, made from the fixed thumbnail template, using a rendered frame of the characters showing a strong emotion, 3 to 5 large words, high contrast, readable at small size. Check the current YouTube thumbnail size and format rules.
- **Thumbnails, Shorts:** pick the best frame as the cover and design the opening frame so it works as the thumbnail. Check current YouTube support for custom Shorts thumbnails.
- **Disclosure:** set the altered or synthetic content setting and the "not made for kids" setting correctly, and disclose AI narration where required. Check the current YouTube rules.
- **Two publishing modes:** (1) **Approve-first:** the video uploads as private, a preview goes to the owner on Telegram, and it publishes after approval. (2) **Auto-publish:** if every quality gate passes, the system schedules and publishes the video itself, with a veto window (for example 2 hours) in which the owner can stop it from Telegram. A video that fails any gate is never auto-published. Recommend approve-first for the first several weeks, then switch on auto-publish once the owner trusts the results.
- Auto-publish only works after Google approves the API project. Until then uploads stay private. Keep the Google Cloud OAuth project in production status, because login tokens of projects left in testing mode can expire after about 7 days, and alert the owner on Telegram if a re-login is ever needed.
- Store the video ID, title, thumbnail, publish time and approval history.

## 7. Quality control gates (nothing is published unless all pass)

Build automated checks, then require owner approval:

1. **Facts:** every claim maps to a stored source. Any unverified number blocks the video and is reported.
2. **Licences:** every asset (model, texture, music, sound, font, voice) is in the ledger with a licence that allows commercial use and the way it is being used. Block anything unknown or non-commercial (for example CC-BY-NC).
3. **Video:** correct resolution and length, no black frames, no frozen sections, no missing textures, no render errors, consistent style, characters not clipping badly through props.
4. **Audio:** loudness in range, no clipping, no silence gaps, voice and captions in sync.
5. **Subtitles:** match narration, no typos, good line breaks, inside safe areas for Shorts.
6. **Originality:** script is not copied from any source, no long quotes, not too similar to previous channel videos, a meaningful and original narrative and editing. This is how to stay within YouTube's policies on repetitious or mass-produced content.
7. **Policy:** no misleading titles or thumbnails, no financial advice presented as guaranteed returns, and include a short "not financial advice" line where relevant.
8. **Publishing mode:** in approve-first mode the owner approves on Telegram (Approve, Reject with reason, Regenerate scene). In auto-publish mode the owner gets a preview with a veto window. Any failed gate holds the video and sends an alert.

When a check fails, fix the cause automatically if possible, otherwise report it clearly.

### Director and review agents (animation quality)

- **Director agent (before rendering):** reviews the storyboard. It checks that scenes vary in location, shot and action, that each scene has a clear emotion, that there is real action and not only talking, that pacing is good and no shot repeats too often. Weak storyboards go back to the scriptwriting agent for a rewrite.
- **Review agent (after rendering):** samples frames from every scene (for example one every few seconds plus the start and end of each scene) and checks them with a free vision model such as Gemini. It looks for face glitches, wrong clothing or colours between scenes, text errors, characters clipping through objects, mouths out of sync and any break from the style guide.
- Scenes that fail are re-rendered automatically up to a set number of tries. If they still fail, they are flagged to the owner with the frames and the reason.
- Limits: free vision quotas are limited, so the agent checks sampled frames, not every frame, and must handle rate limits gracefully. It catches mistakes but cannot fully judge "great", so the owner's approval stays the final check.

## 8. Build stages

Do not skip a stage. Each ends with a real test and a short report.

- **Stage 0: Feasibility test.** Make one 30-second animated scene: two original 2D characters talking in one 3D-style environment, with expressions, a camera move, narration and captions. Run it on GitHub Actions. Measure the real render time and judge the look honestly. If it is not good enough, report it and propose fixes before building anything else.
- **Stage 1: Plan.** Confirm architecture, free-tier limits (check current docs), cost table (should be 0), risks and decisions needed from the owner.
- **Stage 2: Repo and structure.** Create the project layout, CI skeleton, secrets handling, license ledger, style guide.
- **Stage 3: Research and scriptwriting.** Topic shortlist, source store, fact-check, multi-pass scripts and storyboards. Test with 3 topics and show the owner the results.
- **Stage 4: Characters and environments.** Original 2D character rigs with expression sets and wardrobe options, a library of environment plates and props, and a scene builder that works from the storyboard JSON.
- **Stage 5: Animation and rendering.** Body and face acting, lip sync, camera moves, compositing, chunked parallel rendering, retry on failure.
- **Stage 6: Voice and editing.** TTS, sync, music, effects, subtitles, transitions, thumbnails.
- **Stage 7: Shorts.** Vertical export, Shorts-specific scripts and captions, cut Shorts from documentaries.
- **Stage 8: Publishing.** Telegram approval flow, YouTube upload, history log, optional auto-publish.
- **Stage 9: Scheduling and deployment.** Weekly cron, Telegram bot, dashboard, failure alerts.
- **Stage 10: End-to-end test.** Produce one real documentary and Shorts through the full pipeline, including QC gates. Only then say the system is complete, and list anything that is still limited.

## 9. Documentation to deliver

- `README.md` with a simple overview.
- `docs/INSTALL.md` for the laptop and for the accounts, with step-by-step instructions for a non-programmer.
- `docs/DEPLOY.md` for secrets, workflows and Telegram setup.
- `docs/COSTS.md` showing every service, its free tier and its limits.
- `docs/TROUBLESHOOTING.md` with common errors in plain words.
- `docs/QUALITY_CHECKLIST.md` showing the gates above.

## 10. Accounts the owner will provide (never in code)

GitHub (public repo), Telegram bot token via BotFather, Gemini API key (Google AI Studio), YouTube channel and Google Cloud project with the YouTube Data API enabled, Kaggle account (backup rendering). Optional: Oracle Cloud Always Free, only if the owner has a card for verification and agrees.

## 11. Rules that never change

1. No secrets in source code, logs or commits.
2. No paid service without the owner's permission.
3. No copyrighted or unlicensed assets. When unsure, do not use it.
4. No unverified claims in a video.
5. No claiming completion before a real end-to-end test.
6. Keep the visual style and quality bar the same in every video.
7. Be honest about limits, and propose the cheapest working alternative when something is not possible.

**First action for Claude Code:** read this brief, then run Stage 0 and report the real numbers before building anything else.

## 12. Viewer comfort (light touch, quality comes first)

Viewers should feel comfortable watching, but this must never make the videos dull or plain. Use normal good-practice rules, not extreme ones. The animation must still look polished, cinematic and well made. If a comfort rule and animation quality ever clash, find a smoother way to get the same look instead of lowering the quality. No style is safe for everyone, so follow the common WCAG flash guidance as the minimum.

### Visual safety

1. **No rapid flashing.** Never more than 3 flashes in any one second. This is the only hard blocker.
2. **Smooth camera.** Avoid camera shake, whip-pans and fast spinning zooms. Slow, eased camera moves still look cinematic.
3. **Balanced colour.** Calm, rich colours without harsh neon or vibrating colour pairs. Strong contrast and depth are fine.
4. **No sudden brightness jumps** from very dark to very bright scenes.
5. **Clean image and captions.** Denoise renders so nothing shimmers, and keep captions readable with good contrast.

### Audio safety

- Normalise loudness (about -14 LUFS) and avoid sudden volume spikes or piercing sounds.
- Keep music calm and under the narration.

### Emotional and content safety

- Keep the tone informative and inspiring, with no fear tactics or get-rich-quick pressure.
- Treat failures, scandals and real people respectfully and factually.

### Automated comfort checks (add to the quality gates in section 7)

Add these simple automatic checks to the quality gates in section 7. They warn the owner, and only the flash check blocks a video:

1. Flash check (blocks the video if it fails).
2. Loudness and volume-spike check.
3. Caption contrast check.
4. Sudden brightness jump check (warning only).

Show the result as a short comfort note with each approval request. The owner has the final say.

### Quality first

Comfort rules are a safety net, not a reason to make plain or low-effort animation. Aim for expressive characters, good acting, smooth motion and cinematic lighting. While testing, ask the owner how the style feels and adjust only if something is tiring.

## 13. Character variety, branding, packaging and analytics

### Different characters in every video

- Each video gets a **fresh cast designed for its story**. Build a character generator that combines many original parts: face shape, skin tone, hair style and colour, build, age, clothing, accessories, expressions and voice.
- Choose the cast from the story (era, country, job, mood) and save it in a cast file. The lead characters of one video must not look like the leads of the previous videos, so check the new cast against the history.
- Inside one video, each character keeps the same look in every scene, using the character sheet.
- Characters are generic fictional people and must never resemble real people.

### Branding

- An original logo, banner, short intro (3 seconds or less), outro and one fixed thumbnail template, all matching the style guide. Everything must be original or properly licensed and listed in the ledger.

### Packaging

- Auto-assign each video to a playlist, add a pinned comment with the sources and one question for viewers, add a few relevant hashtags, and add chapters to long videos.
- Titles and thumbnails are tested manually in YouTube Studio, because there is no free automated way. Store the alternative titles and thumbnails so the owner can test them.

### Analytics loop

- Pull YouTube Analytics (impressions click-through rate, average view duration, retention and where viewers leave) and send a weekly Telegram report with the best and worst videos and what to change.
- The topic and script agents read these insights to learn which hooks and topics work. Early data is small, so do not overreact to a few videos.
- This needs the analytics permission added to the OAuth setup.

### First 30 days

- Publish Shorts first, learn from the analytics, and launch the first documentary once about three weeks of Shorts have been approved and the style is locked.

## 14. Legal and money safety

This is practical guidance, not legal advice. Suggest that the owner checks important points with a professional.

- **Real people and logos:** use generic fictional characters, never cartoon versions of real CEOs or other real people. Mention brand names only in narration. Do not show company logos, real photos or screenshots without clearance.
- **Claims:** state only sourced facts about real companies and people, in careful neutral wording. Keep a simple corrections process: fix the video or description, and pin a correction if a mistake is found.
- **Income:** the owner must set up the YouTube Partner Program and an AdSense account when the channel qualifies. Check Google's current eligibility thresholds and tax-information steps for creators in India, and keep income records. Suggest talking to a tax professional about Indian tax rules.

## 15. Reliability and API fallbacks

### AI provider fallback chain

- Keep an ordered list of free AI providers in a config file, for example Gemini first, then Groq, then OpenRouter free models. The owner can add more later (such as other free providers) without changing code.
- Each task type (research, scriptwriting, critique, vision review) has its own preferred models. Do not hard-code model names. Read each provider's model list regularly and pick the current best free model for the task.
- If a model fails (rate limit, quota, timeout, renamed or retired model, changed rules, bad output), retry briefly, then switch to the next model, then the next provider. Log every switch.
- Send a Telegram alert when a switch happens, when a whole provider is down, and when every provider is down. If every provider is down, pause the job, keep all progress, tell the owner, and resume automatically when one works again.
- Never use a paid tier. If a free route becomes paid, skip it and warn the owner.
- Outputs from fallback models must pass the same checks. If scriptwriting falls back to a weaker model, tell the owner so the script gets extra review.
- Check each provider's terms. Free tiers may use prompts for training, so never send private information.

### Monitoring and safety

- A free-limit monitor tracks daily usage of every API and warns at about 80 percent, and warns when a free tier changes.
- A keep-alive job stops GitHub from pausing the weekly schedule after a long period without activity.
- Back up the data weekly. Turn on two-step login for the Google, GitHub and Telegram accounts, use minimal-permission tokens, and scan for leaked secrets.
- Send a short monthly health report on Telegram covering costs (should be 0), failures, provider switches and quota use.
- Add the extra accounts to the owner's list: a Groq key and an OpenRouter key, both free tiers.

## 16. Visual consistency and top-level quality plan

The hybrid style (2D characters in 3D-style environments) has one big risk: the characters and the backgrounds can look like they come from different worlds. Solve this with code, so the look is defined by rules and not by eye. Treat this section as part of the style guide and as extra requirements for Stage 0, Stage 4 and Stage 5.

### Make everything look like one world

1. **One scene, one camera, one light.** Place the 2D characters into the same Blender scene as flat cut-outs, so characters and environment share the same camera, lights and shadows. Add soft contact shadows under the feet and light that reacts to the characters. If Stage 0 shows another method looks better, report it and use that one.
2. **One style pass on the whole frame.** After rendering, run every frame through the same code-made look: the same colour palette, outline thickness, soft cartoon shading and light film grain. This hides small differences between assets.
3. **Rules in code.** Fixed character scale, a ground line, fixed camera heights and a fixed list of lighting looks. The scene builder reads the storyboard JSON and follows these rules every time.
4. **Palette lock.** Recolour every asset, including free CC0 props, to the channel palette before using it.
5. **Automatic consistency checks.** The review agent compares frames with the style guide (colour range, character size, shadows, line style) and re-renders scenes that do not match.
6. **Stage 0 consistency test.** In addition to the 30-second scene, show the same character in three different environments and judge honestly whether they look like they belong together. Fix this before building more.

### Visual upgrades

- Use the Kaggle free GPU for final renders of environments and heavier effects (soft shadows, depth of field, glow, subtle motion blur), and keep the GitHub CPU runners as the fallback. Check the current Kaggle quota and rules.
- Rich expressions and acting: eye and eyebrow movement, blinks, small secondary motion, anticipation and settle on every action, and each scene storyboarded with an emotion.
- Colour grading per mood within the palette, subtle vignette and light film grain. The comfort rules in section 12 still apply, so no harsh effects.
- Optional: a hand-designed character set drawn in a free tool such as Krita or Inkscape, if the owner wants a richer look than code-drawn characters. Original art only.

### Voice that sounds expressive

- Annotate each script line with emotion and pace (for example calm, excited, serious, whispered) and use these in the voice generation.
- Test several free open-source voice models (for example Kokoro, Chatterbox, Piper), check each model's commercial licence, and choose the best by listening tests with the owner.
- Tune pauses, emphasis and pacing for storytelling. Generate more than one take for important lines and choose the best one.
- Give each character a distinct voice. Post-process with light EQ, gentle compression and consistent loudness.

### Music and environment sound

- Choose music that matches the mood of each story beat, from CC0 or otherwise commercially safe libraries, and record every track in the ledger.
- Layer the sound: music bed, ambience for each environment (office hum, street, factory), footsteps, object sounds, whooshes and gentle transitions. Duck music under the narration.
- Keep loudness steady and avoid sudden spikes, as set out in section 12.

### Keep improving

- After launch, use the analytics report and the owner's feedback to upgrade one thing at a time (art, acting, sound or grading). Do not change the locked style without the owner's approval.

## 17. Content standards: AI tools and money stories

### Volume and focus

- The plan is **5 Shorts a week and 2 long documentaries a month**. Because there are only 2 long videos a month, each one must be exceptional: deeper research, a stronger script, more review and more render time than a normal video.

### AI tool coverage (real and good tools only)

- Cover new AI tools and major updates to existing tools. A tool or update is covered only if it passes vetting: an official source (announcement, documentation or changelog), a real released product (not a rumour), evidence that it works (documentation, reproducible examples, credible reviews or real use) and a clear group of people it helps. Store the vetting result in the source store.
- Each Short says what changed, who it helps, how it can be used, and its limits, price and free tier (with the date checked). It says clearly what could not be verified. No hype words without evidence.
- Do not show a tool's real screens, logos or branding without permission. Use an animated recreation clearly labelled as an illustration. Real screen recordings can be added later if the owner records them and the tool's terms allow it.

### Money and success stories (how people really earn)

- Use only sourced, verifiable stories: company filings, reputable reporting, public interviews and official statements. Show what they used, their journey and timeline, the numbers, the mistakes and the risks.
- Never present one person's result as typical. Include the survivorship caveat and failure rates where they are known. No promises, no "you can get rich" claims and no income guarantees. Keep the "not financial advice" line.
- Verify income figures with two sources or one primary source, and label self-reported numbers as self-reported.
- Follow section 14 for real people and logos.

### Useful, no filler

- Every video must give the viewer something usable: specific steps, tools, lessons or decisions. The script agent adds a "what the viewer can do with this" beat, and the director agent rejects scripts with padding, repeated explanations or no concrete takeaway.

### Free polish tools

- Render at 720p and improve the picture with free open-source tools on the Kaggle free GPU, with a CPU fallback: Real-ESRGAN to upscale to 1080p, RIFE for smoother motion where needed, and FFmpeg for colour grading and sharpening.
- Check the licence of each tool and its model files, and record it in the ledger. A free enhancement API is optional and only if its free tier allows commercial use. Never use a paid tier.
- The review agent must check that upscaling and smoothing do not create artefacts or break the style and comfort rules.

## 18. Built-in problem solvers (self-checking and self-fixing)

Every known weak point of this project must have a **solution built into the code**, so the system detects the problem and fixes it by itself where possible, and tells the owner in plain words where it cannot. Where this section conflicts with an earlier section, this section wins.

### 1. Expressive voice

- Every script line carries an emotion and a pace tag.
- For each important line, generate several takes with the free voice models. Score each take automatically: a speech-to-text check (for example Whisper) confirms the words are right, and pitch and energy variation (for example with librosa) measures how lively it sounds. Keep the best take and re-generate the weak ones.
- Use a voice router that can try more than one model, then an EQ, compression and loudness chain to polish the result.
- Check the licence of every model and voice. Be honest with the owner that the result is a good narrator, not a human actor.

### 2. Character art

- In Stage 0, build the same scene in two ways and let the owner choose by looking: (a) original code-built 2D characters, and (b) free rigged 3D characters rendered with a cartoon shader, which gives automatically consistent lighting but simpler faces. The hybrid style stays the default unless the test shows another is clearly better.
- A style-lock program recolours and outlines all assets the same way before use.
- If the owner wants a richer look, a one-time hand-made part kit (Krita or Inkscape, original art only) can be added and reused in every video.

### 3. Facts and accuracy

- Keep a **claim ledger**. The script-writing AI may only use claims that are in the ledger, and each claim needs two independent sources or one primary source.
- A different AI model checks the script against the ledger, and code checks numbers, growth rates, dates and currencies.
- Any unverified claim blocks the video and is reported to the owner.
- **Long documentaries always need the owner's approval.** AI fact-checking helps a lot but cannot be perfect.

### 4. Rendering router

- The renderer is a setting, not a fixed choice. Stage 0 benchmarks GitHub CPU and Kaggle GPU, and the system uses the faster working one and switches automatically if one fails or runs out of quota.
- Split long videos into chunks that render in parallel, and retry a failed chunk automatically.
- Check each service's terms for this kind of use before relying on it.

### 5. Publishing and previews

- Upload every video to YouTube as **private** and send the owner the link on Telegram. The owner previews it there, with no file-size or leak problem, and one tap publishes it.
- Apply for Google's API audit early, because it cannot be skipped. Until it passes, the owner taps to publish in YouTube Studio.
- Use approve-first for all long documentaries. Auto-publish is only for Shorts, and only after the owner trusts the results.

### 6. Telegram control and security

- Use a free always-on receiver, for example a Cloudflare Worker (check the current free limits), to receive Telegram messages and start the GitHub workflows. The simpler backup is a GitHub job that checks for messages every few minutes.
- The bot only obeys the owner's Telegram ID. Workflows must never expose secrets to pull requests or forks from other people.

### 7. Lip sync and environments

- Use an open-source lip-sync tool such as Rhubarb Lip Sync (check its licence) to turn the audio into mouth shapes.
- Build a curated set of about 10 to 15 hand-checked environments, then create variants by code (time of day, colour, props). This looks better than building new sets every time.

### 8. Avoiding a mass-produced look

- Use several story templates, and vary casts, voices and music between videos.
- A similarity check compares each new video with past ones (script structure, cast, shots, music) and blocks or reworks videos that look too alike.
- Put real analysis and a takeaway in every video. This lowers the risk but cannot remove it.

### 9. Storage

- Final videos live on YouTube. Only small records stay in git, and temporary render files are deleted automatically.

### 10. Watchdog and handover

- A watchdog agent reads error logs, restarts failed jobs, switches providers and tells the owner on Telegram what happened in plain words.
- It may propose a fix as a GitHub issue for the owner to approve. It never changes the code without approval.
- In the final week of the build, write a plain-language repair guide for common problems, a handover checklist and a list of monthly checks, because the owner will not have Claude's help after the first month.

### 11. Build priority

- Build Shorts end to end first, then long videos.
- If the strong AI models are unavailable and a weaker fallback model is used for a script, pause the script for extra review instead of publishing a poor one.

### 12. Honest limits

- Everything here is free, so the quality target is a good indie animated series, not a studio film. The system's job is to catch and fix its own mistakes, and the owner's taste is the final check.

## 19. Owner decisions, Dec 2026 (this section wins over every earlier section)

Recorded after Stage 0 (see `docs/STAGE0_REPORT.md` and `docs/STAGE1_PLAN.md`).

1. **Look (locked 11 Dec 2026):** cinematic anime stills (SDXL on Kaggle's free GPU) with camera moves, depth parallax and light effects. No AI animation of bodies; heads stay still and only mouths and blinks move. This replaces the code-drawn 2D characters in Blender sets (§3, §6D, §16).
2. **Storytelling:** characters speak (calls shown as split screen, inner thoughts tagged "thinking"); the narrator only sets time and place. Chronological chapters: before → low point → decision → how they started with exact tools → challenges → climb → looking back. Never tell viewers to copy anything; no "steal the steps", playbook or advice framing.
3. **Voices:** Chatterbox (MIT) speaking with invented voices made by Dia 1.6B (Apache-2.0), chosen by the owner by ear; 3 takes per line checked by Whisper; all voices equally loud. No cloned real voices. This replaces Kokoro/Piper (§6E).
4. **Real people:** founders may appear as generic anime characters that do not copy their real faces, always labelled as a dramatisation, with real quotes marked. Fictional side characters are labelled as fictional. No logos, real photos or real screenshots. This narrows §14.
5. **Volume to start:** 2 long videos a month and 3 to 5 Shorts a week (§3).
6. **Shorts:** (a) trailers cut from the long videos; (b) honest AI-tool Shorts with real prices and limits and sources.
7. **Telegram control:** a GitHub job checks for the owner's messages every few minutes; no Cloudflare Worker for now (§18.6).
8. **Rendering:** pictures and voices on Kaggle's free GPU; talking faces, editing and mixing on GitHub's free CPUs (§4, §18.4).
