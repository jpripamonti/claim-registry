# Maintenance

How claims are added and kept current. The fields and version rules are in
[claim-format.md](claim-format.md).

## Principles

1. **Describe, don't prescribe.** A claim says what a source shows under stated conditions.
   Contradictory claims coexist, each with its evidence.
2. **Nothing is deleted.** Claim ids are permanent. A claim left without live evidence is withdrawn
   with a reason; its file and history stay.

## Adding a claim

- Every evidence item meets its tier's requirements, and the quote was found in the source.
- The conditions say no more than the evidence supports: if the source does not name a task type,
  the claim says `unspecified`, not `any`.
- If an existing claim says the same thing, the evidence is added to it instead.

A single observed report is enough.

## When a new model comes out

The weekly check opens an issue naming it. Until it is dealt with, the tools use the advice of the
previous version and say so.

1. Add the version to `vocab/model-families.yaml`, with `inherits` pointing at the previous one.
2. Read the vendor's prompting guide for it. Widen the claims it confirms, add claims for what is
   new, and list under `except` the ones it makes wrong or replaces.
3. Add the model's name to `vocab/model-pages.yaml`. Models that are not for prompting (audio,
   image, embeddings) only need this step.

## When a quote disappears from its page

The weekly check opens an issue with the difference from the saved copy of the page.

- Same advice, new wording: replace the quote (patch).
- Different advice: change the claim's conditions or effect (usually major).
- Advice gone: remove that evidence. If none is left, withdraw the claim (major).

Then run `python3 -m claimreg check-quotes <id> --save-sources` and commit the new copy with the
change. Claims past `review_by` show as stale; they are not removed.

## Licenses

Claim data is under CC BY 4.0. The code (`claimreg/`) is under the MIT license, see `LICENSE`.
