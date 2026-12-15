# Validation tool

A small web tool with which two people code the validation sample of the survey
independently and blind, and a third settles their disagreements. It replaces
filling `validation/coder_A.csv` and `validation/coder_B.csv` by hand; the
statistics are still computed by `python3 analysis.py validate`.

Python 3.8 or later, standard library only. One SQLite file holds the answers.

## What happens, and what the paper may say about it

| Step | Who | What they see | What it is used for |
|---|---|---|---|
| 1. Blind coding | coder A, coder B | title and abstract of each sample record, in an order of their own; search terms highlighted | Cohen's kappa between the coders; accuracy of the labels under test |
| 2. Comparison | coder A, coder B | after step 1 is submitted: the records on which their answer differs from the label under test, with that label and its reason | a second answer, stored apart; shows how often a coder changes after seeing the label |
| 3. Flagged records | coder A, coder B (each record goes to one of them) | the records the AI assistant marked as unsure, with its label from the start | correcting labels in the corpus |
| Adjudication | third person | the records on which the two blind answers differ, both answers, not the label under test | the reference label for those records |
| Confirmation | third person | flagged records whose label the reviewer changed | a second person behind every changed label |

Kept by the server, not by the page:

- During step 1 nothing about the label under test is sent to the browser. With
  `VT_REVEAL=after_submit` (the default) no label is shown until the whole blind
  pass is submitted, so seeing labels on earlier records cannot influence later
  blind answers. With `VT_REVEAL=per_record` the label is shown after each locked
  answer; say so in the paper if you use it.
- A submitted step cannot be changed. Every save is written to a log with its time.
- The flagged records open only after the blind pass is submitted.
- Nobody can read another person's answers. The export opens when both coders
  have submitted step 1.
- When a coder opens the publication through its DOI link, that is recorded.

Kappa and accuracy come from the blind answers of step 1 only. The answers given
after the label was shown (steps 2 and 3) are not independent of the label and
must not be reported as validation of it.

Two records of the sample carry a label that the authors set themselves
(`label_basis` = human in `validation/sample_key.csv`). `analysis.py validate`
counts them and notes that the comparison is not independent for them: a coder
who set such a label cannot validate it.

## Setting up

1. In the repository, pack the data (abstracts, labels, codebook):

       python3 validation_tool/prepare_data.py

   This writes `validation_tool/data/bundle.json`. It holds publishers' abstracts:
   do not publish it. `data/` is in `.gitignore`.

2. On the server, copy this folder, then:

       cp .env.example .env        # fill in the secret and four passphrases
       mkdir -p data && cp /path/to/bundle.json data/
       VT_UID=$(id -u) VT_GID=$(id -g) docker compose up -d --build

   The service listens on 127.0.0.1:8080. Put an HTTPS reverse proxy in front of
   it; the session cookie is marked Secure, so the tool does not work over plain
   HTTP. With Caddy, for example:

       validation.example.org {
           reverse_proxy 127.0.0.1:8080
       }

   Without Docker: `set -a; . ./.env; set +a; VT_DATA=./data python3 server.py`.

3. Give each person their passphrase by a private channel.

To try it on your own machine first: add `VT_SECURE_COOKIE=0` to the environment
and open http://127.0.0.1:8080. Use a copy of the data folder for the trial, so
that the trial answers do not end up in the real database.

## Using it

Keyboard: `Y` `N` include or not, `U` the abstract does not allow a decision,
`Q` `W` `E` `R` the four role questions in codebook order, `1`–`7` the category
(or `1`–`4` the reason for an exclusion), `Enter` save and next, `←` back, `?`
the codebook. In the comparison: `K` keep my answer, `L` take the label.

Answers are saved one record at a time; a coder can stop and continue later.

## Getting the results

Sign in as the admin user and download the zip. It holds:

| File | Content |
|---|---|
| `coder_A.csv`, `coder_B.csv` | the blind answers, in the format of the blind sheets |
| `to_adjudicate.csv` | the blind disagreements with the adjudicator's decisions |
| `after_reveal.csv` | per coder and record: blind answer, label under test, answer after the comparison |
| `flagged_review.csv` | the flagged records: label, reviewer's answer, confirmation |
| `log.csv`, `summary.json` | every save with its time; when each step was submitted |

Copy `coder_A.csv`, `coder_B.csv` and `to_adjudicate.csv` into `validation/` in
the repository and run `python3 analysis.py validate`. The command writes
`validation_results.csv` with agreement, kappa, and the accuracy of the labels
under test. `flagged_review.csv` is not applied to the corpus automatically:
decisions of a person go into the `final_*` columns of the corpus files.

Back up `data/validation.db` (with its `-wal` file, if present) while the work
is in progress; it is the only copy of the answers.

## A later batch: the targeted check

`prepare_targeted.py` packs a batch that is not a random sample: every included
record under role R2, in the categories maintenance and graph search, or without
an abstract, except the records already coded blind in the sample or decided by
a person. The two coders code it blind in step 1; steps 2 and the adjudication
work as before, and step 3 is empty.

    python3 validation_tool/prepare_targeted.py 2026-12-15

writes the new `data/bundle.json`, keeps the earlier bundle beside it, and writes
`validation_targeted_<date>/targeted_key.csv` (why each record is in the batch).

On the server, a new batch needs a new answers file, because the server refuses
to start when `validation.db` belongs to another bundle:

1. Download the export of the finished batch as admin, if you have not yet.
2. `docker compose down`
3. Keep the old answers: `mkdir data/second_sample_2026-12-15` and move
   `data/validation.db` (with `validation.db-wal` and `validation.db-shm`, if
   present) and the old `data/bundle.json` into it. Do not delete them.
4. Copy the new `bundle.json` into `data/`. Only this file changes: `.env`,
   `server.py` and the passphrases stay as they are.
5. `VT_UID=$(id -u) VT_GID=$(id -g) docker compose up -d`

Rules for this batch, which the tool does not enforce:

- A record with no abstract shows only its title, year and venue. Open the
  publication (the link under the title, or a search for the title where there is
  no link) and read its abstract or first page before answering; the tool records
  that the link was opened. If the text cannot be reached, press `U`.
- For a study that has an author of this survey among its authors
  (`author_of_this_survey` in `targeted_key.csv`), that author's answer is not
  used and that author does not adjudicate it.

## Test

    python3 validation_tool/test_tool.py

starts the server on a local port with invented records and checks the rules in
the table above over HTTP.
