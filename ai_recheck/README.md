# ai_recheck/

A second and a third AI reading of the validation sample, made on 8 December 2026.

**This is not the validation by human coders described in `review_protocol.md`,
section 8.** It measures how stable the AI labels are when the reading is
repeated. It does not measure whether they are right: all three readings come
from the same model (Claude Fable 5.2, Anthropic) and can share its errors.

## What was done

The 160 records of the validation sample (`validation/sample_key.csv`) were coded
again by two further instances of the model. Each worked alone. Each was given
the title, year, venue and abstract of the records, in the order of one of the
two blind coding sheets, and the text in `task.md`, which is sections 2 to 4 of
`taxonomy_codebook.md` with a short instruction on the answer format. Neither was
given the task text of the first reading (`ai_screening_task.md`), any label, or
the answers of the other.

The statistics were computed with the same code as the human validation
(`analysis.py validate`), with the two re-readers in the place of the two coders
and no adjudication.

## Files

| File | Content |
|---|---|
| `task.md` | The task text given to both re-readers |
| `reader_1.csv`, `reader_2.csv` | Their labels and one-line reasons, by record key |
| `disagreements.csv` | The records on which the two re-readers disagree |
| `differences_from_first_pass.csv` | The records on which both re-readers agree with each other and differ from the label used in the survey |
| `results.csv` | Agreement between the two re-readers; agreement of the labels used in the survey with the label on which both re-readers agree |

## Result in brief

The two re-readers give the same label (excluded, or the same category) to 155 of
the 160 records (Cohen's kappa 0.96). On those 155 records the label used in the
survey is the same for 93.2%, weighted for the stratification (95% bootstrap
interval 89.0% to 96.7%).
