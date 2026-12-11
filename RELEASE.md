# Artifact provenance and release

This standalone snapshot has an independent Git history. The final manuscript TeX and PDF are byte-identical to the consolidated version. Archived solver logs, receipts, source patches, protocols, and reported results retain their original bytes. The artifact entry point, claim paths, and checker were adapted to the standalone layout. Historical checksums remain frozen. The offline checker resolves the four legacy report and manuscript paths against the original snapshot in kani-replay/archive/pre-addendum or the earlier Addendum 01 snapshot preserved under Addendum 02.

## Review and public release

For double-anonymous review, use the exported artifact tree without Git history and follow the chosen venue's submission instructions. Before sharing a named public repository or DOI that identifies the authors, confirm the venue's timing and anonymity rules. The previous FormaliSE call illustrates why paper and artifact anonymity can differ. [FormaliSE research track](https://2027.formalise.org/track/Formalise-2027-papers) · [FormaliSE artifact track](https://conf.researchr.org/track/Formalise-2027/Formalise-2027-artifact-track)

For a public version, use a release tag and archive that exact version. Add author and citation metadata once authorship and release terms are confirmed. Zenodo can archive a repository release and provide a versioned citation target. [Zenodo release documentation](https://help.zenodo.org/docs/vcs/archive-software/vcs-upload/)

## Rights and source attribution

The research package has no blanket redistribution license assigned in this snapshot. Confirm author-approved terms for the manuscript, original analysis code and generated research data before publishing. The extracted Rust code and relevant patch context derive from the pinned upstream repository. Its copyright and license notices are included and apply to that material. [Third-party notices](third_party/verify-rust-std/) · [Pinned upstream tree](https://github.com/model-checking/verify-rust-std/tree/6503980d324f6b44bf372da0d1204920bfbf6f97)

The DivRem ledger records input hashes and documents reconstruction from the pinned ContractChecking benchmark. It distributes the study's proof outputs and SMT inputs. The tool-source audit links to pinned sources. Public issue, review and CI evidence is attributed in the evidence indexes. [DivRem protocol](docs/decision-relevant-assurance-phase-0b/divrem_protocol.md)
