# Decision Room AI

- Work only on the explicitly assigned task and paths. Read the technical design, development plan, and relevant API contract before making changes.
- Explain proposed file responsibilities, data flow, and verification before coding. Coordinate changes to shared contracts, schemas, dependencies, or another developer's files.
- Use fake or mocked models in tests. Paid calls require an enforced spend ceiling. Keep the server on loopback.
- Keep credentials, logs containing private text, source PDFs, and local databases out of Git. Keep student text, session secrets, and private teaching materials out of logs.
- Verify the assigned behavior and report actual results and gaps. Humans review changes and own Git operations unless explicitly delegated.
