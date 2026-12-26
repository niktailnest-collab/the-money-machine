# The studio's skills

What a careful person did by hand for the first documentary, written down and built in, so that the studio does it alone.
Each guide is given word for word to the free AI that does the job; the code around it does the counting, never the AI.

| Skill | Rule book | Done by | When |
|---|---|---|---|
| Choose the strongest story | CHOOSE_THE_STORY.md | studio/research.py `compare` | with every story search |
| Decide whether the evidence is enough | (in code) | studio/research.py `coverage`, `good_enough` | after research |
| Write the script | WRITE_THE_SCRIPT.md, studio/doc_write.py `HOUSE`, studio/examples/doc_example.json | studio/doc_write.py | per film |
| Check every line against its source | SOURCE_CHECK.md | studio/audit.py | before a script is accepted |
| Plan the pictures | studio/doc_write.py `SHOWS`, identity/README.md | studio/doc_plan.py | per film |
| Give the film its own look | studio/looks.py | studio/doc_write.py chooses, never one of the last two | per film |
| Watch every shot of the film and Short | WATCH_THE_FILM.md | studio/watch.py | after every cut; repairs by itself, up to two rounds |
| Measure light, text, sound and pace | identity/identity.json | identity/gate.py | with every cut |
| Wait for free allowances | (in code) | studio/conductor.py `next_free` | when one is used up |
| Find out why something failed | KNOWN_FAILURES.md + ../DOCTOR_RULES.md | studio/doctor.py | when a step fails twice |
| Keep the owner's review page clear | REVIEW_PAGE.md | tests/test_site.py | with every change |
| Test itself | tests/exams | studio/exam.py | on the 3rd of each month |

## Changing a guide
Edit the text file; the next run uses it. Then hold the exam (write `all` into ops/SKILLS_EXAM): the marks in
data/skills_exam.json must not fall. Never put an exam's answers into a guide (a test guards this).
