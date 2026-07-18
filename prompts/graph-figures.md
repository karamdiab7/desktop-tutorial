# Add question figures to the graphify graph (vision pass)

The last graphify build mapped all the code but SKIPPED the images (they need a
vision-model semantic pass, which costs credits and wants parallel agents). Do
only the images now and MERGE them into the current graph — do NOT rebuild the
code graph.

## What to map
The ~230 medical figures in `assets/imported/**` (ECGs, X-rays, histology,
etc.), each referenced by questions via `questions.image` /
`explanation_blocks`. They are SHA-named, so their filenames say nothing — the
vision pass is what gives each a real description ("ECG: inferior STEMI",
"CXR: right lower lobe consolidation") and lets it link to the right topic.

## How
1. Use the Claude Code session model for the semantic pass (no extra API key —
   uses my Claude subscription, not a paid key). Run the vision extraction in
   PARALLEL via subagents/the Task tool so 230 images don't go one-by-one.
2. Extract ONLY the image directory into its own graph, e.g.
   `graphify extract ./assets/imported` (or `/graphify ./assets/imported`),
   writing to a separate output so it doesn't clobber `graphify-out/graph.json`.
3. MERGE it into the existing graph, don't replace:
   `graphify merge-graphs graphify-out/graph.json <images-graph>.json --out graphify-out/graph.json`
4. Re-cluster so the new image nodes join communities and get labels:
   `graphify cluster-only . --graph graphify-out/graph.json`
5. Regenerate `graph.html` + `GRAPH_REPORT.md`.

## Cost check first
Before running the full 230, do a 3-image test end-to-end (extract → merge →
confirm they appear as nodes linked to a topic), report the rough time/credit
cost, and only then proceed. If it's clearly too expensive, stop and report —
don't burn a large amount without confirming.

## Verify
Open `graph.html` (or query the graph) and confirm image figures now appear as
nodes, described by content, linked to their question/topic. Report how many
images were added and the total node/edge count before vs after. Commit + push
the updated `graphify-out/` when done.
