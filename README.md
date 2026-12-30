# Orrery

**Git history, as an orrery.**

Orrery turns any git repository into a single, self-contained HTML file: commits become glowing orbs arranged by time and author, parent links draw the graph, and a timeline replays the project from birth to present. Pan, zoom, scrub, inspect a commit, or export a 2400×1500 image to share the shape of a project.

No server. No account. No build step. One HTML file that runs offline.

```text
        ●───────●
       ╱ ╲     ╱ ╲
      ●   ●───●   ●
     ╱         ╲    ╲
    ●           ●    ●
     ╲         ╱    ╱
      ●───────●────●
```

## Quick start

Requires Python 3.9 or newer. There are no third-party dependencies.

See the demo immediately:

```bash
python orrery.py --sample -o sample.html
```

Open `sample.html` in a browser. Then build one for a real repository:

```bash
python orrery.py /path/to/repository -o history.html
```

On Windows, run `start history.html`; on macOS, `open history.html`.

Useful options:

```text
usage: orrery [-h] [-o OUTPUT] [--title TITLE] [--max-commits N] [--sample] [path]
```

- `-o, --output` output path (default: `orrery.html`)
- `--title` page title (default: repository name)
- `--max-commits` commits to include (default: 2000)
- `--sample` build the built-in demo

## What you get

- **Branches and tags** — local branch tips and tags are labeled directly on the orrery.
- **Playback** — press Play (or Space) to replay history from the oldest commit to present; drag the timeline to jump anywhere.
- **Graph links** — parent-child commits are drawn as connections, so merges and branches are visible.
- **Detail on demand** — hover a commit for its message, author, date, short hash, and local refs.
- **Move around** — drag to pan, scroll to zoom, `R` to reset the view.
- **Share the image** — Save image exports the full history as a PNG at 2400×1500.
- **Portable** — the output is one HTML file with the data embedded. Email it, drop it in Slack, or put it on GitHub Pages.

## How it works

`orrery.py` shells out to `git log --all` and `git for-each-ref`, then embeds the result as JSON inside a single HTML document. A canvas draws the commits, edges, labels, and timeline. There is no backend and no network calls at runtime.

Commit layout is deterministic: x is authored time, y is grouped by author (top 18 authors get their own lane; everyone else shares one lane), with stable per-commit jitter from the commit hash. This keeps the orrery readable without requiring a full graph-layout algorithm.

## Limits

- History is capped at 2000 commits by default. Lower it for tiny repos or raise it for large ones; very large repositories can become visually dense.
- The visualization shows commit metadata and graph structure, not file diffs.
- Author lanes are an editorial choice, not a claim about branch topology.
- The sample is synthetic; real repositories show your actual history.

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).