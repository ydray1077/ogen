# School regulations (תקנון בית ספרי) — design (draft for approval, 2026-12-11)

**Why:** the plan agent works from director-general circulars only. A school also has its own regulations, and
staff want steps that reflect them — as long as they do not contradict a circular. Circulars always prevail; the
regulations only complement them. Branch `school-regulations` (off `plan-v2`); merged only if it works. If merged,
the move is documented in the app presentation.

**Goals**
- A new page "פרופיל בית הספר" where the school uploads its regulations: PDF, MD, DOCX or an image (PNG/JPG).
- Plans gain separate steps labeled "לפי תקנון בית הספר", each with its source and yellow highlight.
- A conflict between the regulations and a circular: the step follows the circular, and a box at the bottom of
  the steps says clearly that there is a conflict, quoting both the regulation and the circular.

**Non-goals / anti-goals**
- Uploading is optional. With no regulations the app behaves exactly as today: same prompts, same steps, same
  timing. Anything else is a failure even if the feature works.
- A regulation line never overrides or replaces a circular line.
- One school; one active regulations file (a new upload replaces the old one; delete returns to normal).

**Approaches**
- (A) search the regulations like the circulars (RAG, a third collection). Good for long files; may miss a section.
- (B) put the whole text in the prompt. Sees everything; heavy for long files.
- (Chosen by the user) **both, chosen automatically at upload**: a short file goes into the prompt in full; a long
  one is searched. Threshold: **12,000 characters of extracted text** (about 4–5 pages) — my call.

**Design**
- **Storage (knowledge):** the regulations are always split into sections and stored as collection
  `regulations` (with embeddings), plus one metadata row: file name, uploaded at, character count, mode
  (`full` / `search`). Splitting even short files gives every section an id, so citing, the code checks and the
  yellow highlight work the same way in both modes.
- **Text extraction (knowledge):** MD as is; DOCX by python-docx; PDF by pypdf, and if a page has almost no text
  (scanned) it is read as an image; images are read by Claude on Bedrock (AWS Textract does not read Hebrew).
  Legacy `.doc` is rejected with a message asking to save it as DOCX (supporting it needs LibreOffice on the
  server). Max 10 MB.
- **Upload path:** frontend → records (`/school/regulations`, permission `roles.manage` to upload/delete; any
  signed-in staff may view) → knowledge (service token). The page shows the file name, date, mode, the extracted
  text for checking, a replace button and a delete button.
- **Agent:** after `retrieve`, if regulations exist: mode `full` → all sections; mode `search` → sections found
  per concern. They go into the duties and recommend prompts as a separate block, "תקנון בית הספר — משלים בלבד",
  with the rule: circulars prevail; a regulation line only adds what the circulars do not say; on a conflict
  follow the circular and report the pair. The duties step returns lines of kind `school` and
  `school_conflicts: [{school_chunk, circular_chunk, note}]`. With no regulations, no block and no rule are added.
- **Code checks (verify):** a `school` line must cite a regulations section that was given to the model; a
  conflict must cite one given regulations section and one given circular section, else it is dropped; a `school`
  line that cites a section listed in a conflict is dropped. Conflict quotes and highlights are attached from the
  stored text, as with circular lines.
- **Plan record (records):** `school_conflicts` saved with the plan (new JSON column, default empty).
- **Screen:** in the plan, after the circular steps, a section `צעדים לפי תקנון בית הספר (N)` with the source
  button showing "תקנון בית הספר"; at the bottom of the steps, when there are conflicts, a highlighted box
  "סתירה עם תקנון בית הספר — הצעדים נקבעו לפי חוזר המנכ"ל" with, per conflict, the regulation quote, the
  circular quote and a one-line note.
- **Demo data:** a synthetic regulations file for the demo school, including one rule that deliberately conflicts
  with a circular, so the conflict box can be shown.

**Left to the builder:** section splitting rules, the search K for regulations, the exact page layout.

**Checks:** unit tests for extraction per format, mode choice by length, verify rules, the records route and
permission, the frontend helpers; a test that with no regulations the prompts are byte-identical to today;
a real plan on the server with the demo regulations (short and long) showing school steps and the conflict box.
