# Mental Health Student Portal

A check-in portal for students and a queue for counselors. A student answers the PHQ-9, the GAD-7, the four TAPS-1 questions about substances, two statements about AI and other habits (from alcohol to prediction markets, loot boxes, day trading and dating apps) and an optional box for anything else, sees the result first, and decides whether the counseling staff may see it. Only the check-ins that students share reach the staff queue, where they are sorted by a suggested urgency.

Answers that need a closer look lead to short follow-up questions from tested scales: the C-SSRS screener after the last PHQ-9 question, TAPS-2 after a positive TAPS-1 answer, and four questions based on ICD-11 for every habit the student ticked. What students write is coded into topics with a risk tier, a resource need and the matching CLICC concerns, and the student can mark any topic as "not what I meant" before it counts. Text about being pushed into crime or violence, or about hurting someone, is treated as the most urgent kind, and the portal still never sends anything anywhere on its own: it asks the student, offers contact the same day with one button, and says what stays confidential.

After sharing, the student sees when to expect contact, the only number and email the counselors use, and how to tell a real call from a scam. When a counselor takes the case, the student gets a notification with the counselor's name and a call-back code that the counselor says at the start of the call. A student can ask for a counselor of a certain gender or one who speaks their language. The community page suggests groups, lines and a short note on what to do now, from the answers or from a few words the student types, with the typo tolerant word matching of dotMate. Sexual wellness (STIs and herpes, HIV testing and PrEP, a possible HIV exposure, sexual assault and consent, dating and relationship violence) is one of its areas. The staff have a trends page with counts where anything from 1 to 9 is hidden.

The first version was a data structures course project at the University of Florida by Ricardo Carvalheira, James Min and Mihir Patel (2023), with a hash table and a B-tree that were written by hand. This version keeps the Flask code base and the idea, and fills in what the original README promised and the code never did. The portal now reads its records from SQLite only. The course data structures and their benchmarks live in `bench/`, and the saved results are on the Benchmarks page of the app, next to Screening math in the top bar, as the benchmarks were part of the original app. The long explanation, with the research and the benchmarks, is in the post at https://mihirp161.pages.dev/posts/mental-health-student-portal.html and the app runs in the browser at https://mihirp161.pages.dev/demos/mental-health-portal/, where Benchmarks is in the top bar.

Everything in the database is made up. Names come from two short lists and the check-ins come from a simple random model. The portal is a course project and it is not medical advice. The screens use the University of Florida colors (https://brandcenter.ufl.edu/colors), with orange kept off text because it is too light for it on white, and the portal is not affiliated with or endorsed by the university.

## Run it on your machine

```
pip install -r requirements.txt
python -m portal.seed portal.sqlite3
flask --app portal run
```

The seed script builds 5,000 fictional students, six counselors and about 2,400 check-ins. Every demo account has the password `demo`. Sign in as the students `DD4201` (new), `DD4202` (getting better), `DD4203` (getting worse) or `DD4204` (AI, gaming and vaping, with follow-up questions waiting), or as the counselor `E1`.

For anything that is not a demo, set `PORTAL_SECRET` to a long random value and leave `PORTAL_PBKDF2_ITERATIONS` at its default of 600,000. The seed script hashes the demo passwords with only 1,000 rounds, so that the browser demo stays fast, and it should not be used for real accounts.

## What is in the repository

```
portal/              the Flask app (routes, templates, scoring, database)
portal/scoring.py    PHQ-9, GAD-7, TAPS-1 and TAPS-2, the C-SSRS screener, the four question tests,
                     and the urgency, priority and resource need of a check-in
portal/codebook.py   the codes for free text: risk tier, resource need and CLICC concerns per topic
portal/community.py  the topics with their keywords, the groups and lines, and the notes on what to do now
portal/matcher.py    the typo tolerant keyword search, built on the word similarity of dotMate
portal/campus.py     what changes from one campus to the next: the counseling center's contacts, the
                     reach-out promise for each urgency, the reminder after 14 days, counselor preferences
portal/trends.py     the counts of the staff trends page, with small counts hidden
portal/benchmarks.py the Benchmarks page: the saved results in portal/benchmarks.json and their figures in
                     portal/static/bench
eval/                hand labeled sentences and the script that checks the keyword matcher against them
tests/               tests for the scoring, the codes, the matcher, the passwords and every route
bench/               the course data structures, the benchmarks, the raw results as JSON, the script that
                     draws the figures and the one that writes the results for the Benchmarks page
emulator/            what it takes to run the app in a browser, with no server (see below)
```

## Tests

```
python -m unittest discover -s tests -t .
```

The tests walk through the student and staff pages with Flask's test client, including the permission checks and the form tokens, and check the scoring bands and the rule for the ninth PHQ-9 question. The newer ones check the C-SSRS triage, the TAPS-2 scores and the vaping gap, the four question tests, that answered follow-up questions replace the counting of ticks and skipped ones do not, that text about pressure to hurt someone is Immediate until the student says it is not what they meant and is shared only when the student asks, that typos are found and everyday sentences find nothing, that every topic has a group, a note and a code, that the topics about periods are gone, that the lab pages are gone and the Benchmarks page shows every saved result with its figure, that small counts are hidden on the trends page, that a counselor preference reaches the case page, and that a database from the first version gets the new columns and tables when it is opened. The tests of the course data structures compare them with a Python dict after random operations, and two of them document what the original B-tree does, so they pass while the old bugs exist.

## Checking the keyword matcher

```
python eval/matcher_eval.py
```

`eval/sentences.tsv` holds 164 sentences labeled by hand. On them the matcher reaches a precision of 0.85 and a recall of 0.72 over all topics, and a recall of 0.63 for the topics about risk to the student or to others, so text only adds to the ninth PHQ-9 question and the C-SSRS and never replaces them. The script lists every mistake and writes `eval/matcher_eval.json`, and a test fails when the numbers change, so the numbers quoted here and in the post stay true. The same person wrote the keywords and the sentences, so real text will do worse. Before real use: have two trained people code a sample of real notes (with consent and without names) on their own, measure their agreement with Cohen's kappa, settle the disagreements, and compare the matcher with the agreed codes per topic. The share of codes that students mark as "not what I meant" on the trends page is a running check after that.

## Before real use

- The text about what stays confidential on the result and community pages is a placeholder. The exact limits depend on the state and the campus, and the counseling center's legal and clinical advisors write the real version (`confidentiality` in `portal/templates/_macros.html`).
- The tiers, resource needs and CLICC crosswalk in `portal/codebook.py`, and the notes in `portal/community.py`, are a first proposal and need review by clinicians. `VERSION` in the codebook is stored with every code, so change it when the book changes.
- The adapted four question tests (AI chatbots, dating apps, trading, loot boxes, shopping) are not validated, and the C-SSRS screener and its triage should be reviewed for self-report use.

## Keeping the groups and notes current

The national groups, help lines and notes in `portal/community.py` were checked in December 2026. While checking them, the national problem gambling helpline had moved to 1-800-MY-RESET (January 2026) and one well known grief network had closed (May 2026), so check every link, number and note again at least once a year. A new kind of habit usually needs a topic with a few keywords, an area, a note and a codebook entry, a line in `ADDICTION_GROUPS` in `portal/scoring.py`, its groups, and a four question test or TAPS-2 part in `scoring.py`. Keys that are already stored with check-ins are never renamed. The campus groups, the counseling center's numbers and its email are invented for the demo campus, and a real campus replaces them in `portal/campus.py` and `portal/community.py`.

## Benchmarks

```
python bench/run_native.py hash          # also: structures, orders, failures, deletes
node bench/run_pyodide.mjs <folder with pyodide.mjs> . bench/results/pyodide.json
python bench/plot.py portal/static/bench          # the figures of the post; the Benchmarks page shows fig2 to fig7
python bench/summary.py                           # writes portal/benchmarks.json for the Benchmarks page
```

The course project's structures are in `bench/structs` (clean versions, and the original classes with only unused imports removed). All experiments use the IDs `DD1` to `DDn`, like the course dataset, and every lookup number is the median of seven passes of 5,000 random lookups. The files in `bench/results` are the numbers that the post uses. They were measured on one core of a cloud virtual machine, so expect them to move by 10 to 20 percent between runs.

## Running in the browser

`emulator/boot.py` is the bridge that runs inside Pyodide and answers the requests of the host page with Flask's test client. `emulator/build_demo.py` packs the app, the pure Python libraries that Flask needs and a seeded database into one zip. The host page files are in `emulator/host`, and they are the same ones that the Swamp Services demo uses, with a different tour and persona list, `figuresUrl` in `assets/config.js`, which tells the app where the post's figures are so that its Benchmarks page does not need its own copies, and a link at the top right that goes back to the page of the site the visitor saw last.

```
python emulator/build_demo.py dist
node emulator/test_bundle.mjs <folder with pyodide.mjs> dist/portal-bundle.zip
node emulator/test_host.mjs emulator/host <folder with pyodide.mjs> dist/portal-bundle.zip <path to jsdom>
```

The two tests run the bundle inside the real Pyodide runtime in Node.js, and the second one loads the host page in jsdom with a stand-in worker. Neither of them replaces a look in a real browser. `emulator/make_preview.py` and `emulator/make_figure_callback.py` draw the two portal screenshots of the post inside the same browser frame (`emulator/frame.py`).

## Accolades

*Our project was nominated to the Top Projects list out of 450+ online student classes.*

![image](https://user-images.githubusercontent.com/47681434/236592750-0483cd12-b6a3-488f-8af2-a346eedbf1e1.png)

*Our project was citated in [A Data-Oriented Academic Burnout Monitoring and Assessment System Based on Student Academic Behavior](https://www.researchgate.net/publication/403691127_A_Data-Oriented_Academic_Burnout_Monitoring_and_Assessment_System_Based_on_Student_Academic_Behavior) ([pdf in the repo](https://github.com/mihirp161/MentalHealthStudentPortal/blob/main/accolades/IJIRT194282_PAPER.pdf)).*

<img width="1235" height="672" alt="ResearchGate" src="https://github.com/user-attachments/assets/145e2a8a-03b6-43fd-bfdb-daba4ea1a20f" />

## License

Unlicense, which puts the code in the public domain. The full text is in the LICENSE file.