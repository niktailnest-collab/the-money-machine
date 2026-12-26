# Skill: recognising a failure the studio has had before

Compare the log with these cases first. They all really happened.

| What the log shows | What it was | What helps |
|---|---|---|
| "free allowance used up", HTTP 429 with "PerDay" or "quota" | a free service's day is over | kind = external, change nothing: the studio waits (Google returns at midnight in California) |
| HTTP 503 "high demand", timeouts from one AI service | the service is busy | transient, change nothing |
| A Kaggle job that ends "COMPLETE" but with pictures and no moving scenes | its disk was full: downloaded models were never deleted | code: delete a finished model before the next is loaded (`lighten()` in kaggle/doc/run.py) |
| "No space left on device" anywhere | the same | the same, in that script |
| A picture job without any GPU, or "CUDA is not available" | Kaggle gave no graphics card (weekly hours used up, or a queue) | external / transient |
| All research facts rejected, or facts about another person | a namesake, or a loose name match | code in studio/research.py (`really_theirs`, `is_about`); never loosen the match to get more facts |
| The writer's script is refused three times | the story is too thin, not a bug | change nothing; the studio takes the next story |
| JSONDecodeError on an AI answer | the answer was cut off or had chatter around it | code: ask for less at once, or read it with `ai.parse_json`; never accept half an answer |
| "answer cut off at ... tokens" from a Gemini model | its thoughts used up the room meant for the answer | code: more room in `_gemini` (studio/ai.py), not a shorter question |
| "no answer for A03, ..." from the source check | the AI skipped lines | transient |
| Regular job "has not worked for a while" though it runs | it is a long job; the alarm limit was too short | config in studio/watchdog.py, only if the job's own log shows it is alive |
| git push rejected, non-fast-forward | two jobs saved at once | transient: .github/push.sh tries again |
| YouTube 401 or "invalid_grant" | the owner's YouTube permission expired | external: the owner has to renew it |

Three habits that found these: look at what the step really produced, not at whether it says "success"; count the
output against the plan; ask what changed since it last worked.
