# tfl-book

The [Zcash Trailing Finality Layer](https://daira.github.io/tfl-book/) design book.

This repository is the source text and rendering configuration for the book. To read the book, use the link above.

The `mdbook` tool renders the contents into a pretty format from `markdown` based source code

## GitHub CI

There are three GitHub CI workflows:

- `merge-acceptance.yaml`: triggers on `pull_request` to check that `mdbook build` succeeds and there aren’t dangling `md` files (e.g. you remove an entry in `SUMMARY.md` but forget to rm the file.)
- `render-site.yaml`: triggers on `push` to `main` to render the site to https://daira.github.io/tfl-book/
  - **Warning:** this workflow relies on full read/write access to the `gh-pages` branch. Don’t mess with that branch unless you're very confident in the impacts.
- `zizmor.yaml`: triggers on `pull_request` and on `push` to `main` to audit the workflows with [zizmor](https://docs.zizmor.sh/).

## `git-hooks`

There is a directory `git-hooks` that we advocate all contributors use.

Use this command to enable it:

```
git config --local core.hooksPath git-hooks
```

## Prerequisites

Note: Nix users can rely on `flake.nix` which packages the final rendered HTML into `<prefix>/share/doc/tfl-book`. Users can install this via `nix profile install 'github:daira/tfl-book'`, or to build the local version `nix build`. `nix develop` gives a shell with `mdbook`, its plugins, and the other prerequisites, at the versions that `flake.lock` pins.

### Rust prerequisites

These are the versions that CI uses, which are set in `.github/actions/mdbook-tools/action.yml`. The plugins must come from the same mdbook generation as `mdbook` itself: a plugin for mdbook 0.4 cannot read what mdbook 0.5 sends it.

- `cargo install --locked mdbook@0.5.4`
- `cargo install --locked mdbook-graphviz@0.3.1`
- `cargo install --locked mdbook-katex@0.10.0`
- `cargo install --locked mdbook-linkcheck2@0.13.0`

### Other prerequisites

- `graphviz` - on debian-like: `sudo apt install graphviz`
- `python3`, to run the preprocessors in `util/`. `preprocessor-admonish.py` renders the book’s `admonish` blocks in place of `mdbook-admonish`, which does not support mdbook 0.5. `preprocessor-mathml.py` keeps Markdown from reading the text inside the MathML that `mdbook-katex` writes for screen readers.

## Rendering

- `mdbook build`
- `python3 util/check-contrast.py` checks that the themes of the book just built meet the contrast that WCAG recommends. CI runs it, as does the `pre-commit` hook.

## Release Process

Releases are defined as distinct revisions that embody a consistent set of changes from the prior releases, identified by a version with `XXX.YYY.ZZZ` format. Releases serve a few purposes. They

- ensure that readers can better notice changes or updates between readings or in discussions with others;
- signify that the authors have converged after a period of editing onto a coherent integrated result;
- signify approximate maturity of the design, based on the version number; and
- serve as a natural milestone for announcements on design updates.

### Versioning Schema

The versioning scheme isn’t precise and roughly follows this rubrik:

When a version `X.Y.Z` increments, the scope of change since the prior release is implied by the new version:

- `<X+1>.0.0` - This release represents a complete, well analyzed design which the authors believe could be a suitable candidate for Zcash (or other crypto networks) to productionize by developing conforming implementations that activate in production.
- `X.<Y+1>.0` - This release introduces or changes substantial design decisions or analyses, or it changes the presentation (such as the order or content of chapters) significantly. A reader of only the prior release may be missing essential details in understanding this new release.
- `X.Y.<Z+1>` - This release improves the wording, layout, rendering, or other content in a manner that doesn’t rise to the threshold of the previous case.

### Release Process

To create a new release:

1. Decide that the `main` branch is in a coherent state without likely sources of confusion or self-inconsistency.
2. Decide the new release’s version as in [Versioning Schema](#versioning-schema) above.
3. Create a release branch named `release-<NEW VERSION>`.
4. Update the release branch with these changes:
  - `book.toml`: Modify the `title` to end with `vX.Y.Z`. This ensures the version is visible to readers on all pages.
  - `src/version-history.md`: Introduce a new heading `## X.Y.Z - <RELEASE TITLE>` above all prior entries (i.e. reverse chronologically).
    - The `RELEASE TITLE` should be a shorthand title capturing the primary change of the release.
    - The release body should always begin with a link titled `Issue Tracking` that navigates to the GitHub milestone page of completed issues in this release.
    - The rest of the release body should be a one- to three-sentence summary of changes. Readers who need more detail can follow issue tracking.
  - `src/introduction.md`: The first paragraph says `This is <VERSION LINK> of the book.` Update that link to point to the new release’s entry in `src/version-history.md`.
5. Submit those changes for GitHub pull-request review, resolve any blocking concerns, then merge to the `main` branch. Note: This step will render the release.
6. Create a git tag on the git commit that merges into `main`: `git tag vX.Y.Z && git push --tags`

Note: We don’t use GitHub "releases" since there’s no release artifact other than the already published rendering.
