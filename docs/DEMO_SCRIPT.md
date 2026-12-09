# Nirnay competition demo

## Prepare

Build and run from the README using fake-model mode and a fresh seeded database. For the PDF walkthrough, generate the synthetic Alder Works case from `backend`. The curated-copy route is also available in fake-model mode. Keep the model indicator visible in the boardroom.

```sh
uv run --locked python -m app.cases.demo_pdf alder-works-demo.pdf
```

For the PDF case, use “How should Alder Works respond to the inspection bottleneck?” as the dilemma and “Use source evidence to compare capacity decisions.” as a learning objective.

## Student walkthrough

1. Select *The price of growth* in the Case Library and start the simulation. Read the dilemma in the dossier and identify the acting CEO's decision.
2. Ask Finance and Operations the same second-shift question. Open an evidence citation and compare how the two roles use the exhibit.
3. Commit **Add a second shift** with a rationale. Open **Consequences** and point to capacity increasing from 100 to 112 and the waitlist falling from 12 to 8 weeks.
4. In the second round, choose **Write a strategy** and use “Cap orders at verified output.” Confirm the mapped option, then download the transcript.
5. Rewind to the second opening, show that the production decision remains, select a different market option, and download the resulting transcript.

## Professor walkthrough

1. Open Case Studio and upload a cleared text PDF, or copy the curated case. Add a dilemma and a learning objective.
2. Generate the draft, inspect its source references, change the title, and save the revision. Show the student preview.
3. Approve and publish. Open the new version and verify the public brief. The original student session stays pinned to its original version.
