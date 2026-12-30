#!/usr/bin/env python3
"""Orrery: turn any git repository into a shareable constellation of its history."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

FIELD = "\x1f"
RECORD = "\x1e"


class GitError(Exception):
    """A git command failed."""


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
        raise GitError(detail)
    return result.stdout


def collect_commits(repo: Path, limit: int) -> list[dict[str, Any]]:
    fmt = FIELD.join(
        ["%H", "%P", "%an", "%at", "%s"]
    )
    raw = run_git(
        repo,
        "log",
        "--all",
        f"--pretty=format:{fmt}{RECORD}",
        "-n",
        str(limit),
    )
    commits: list[dict[str, Any]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split(FIELD)
        if len(parts) != 5:
            continue
        commit_hash, parents, author, date, subject = parts
        commits.append(
            {
                "hash": commit_hash,
                "parents": [parent for parent in parents.split() if parent],
                "author": author,
                "date": int(date),
                "subject": subject,
            }
        )
    commits.sort(key=lambda commit: (commit["date"], commit["hash"]))
    return commits


def collect_refs(repo: Path) -> list[dict[str, str]]:
    raw = run_git(repo, "for-each-ref", "--format=%(objectname)%09%(refname)")
    refs: list[dict[str, str]] = []
    for line in raw.splitlines():
        if "\t" not in line:
            continue
        commit_hash, refname = line.split("\t", 1)
        if refname.startswith("refs/heads/"):
            refs.append(
                {"sha": commit_hash, "name": refname[len("refs/heads/") :], "type": "branch"}
            )
        elif refname.startswith("refs/tags/"):
            refs.append(
                {"sha": commit_hash, "name": refname[len("refs/tags/") :], "type": "tag"}
            )
    return refs


def build_data(repo: Path, title: str, limit: int) -> dict[str, Any]:
    commits = collect_commits(repo, limit)
    if not commits:
        raise GitError("this repository has no commits yet")

    known = {commit["hash"] for commit in commits}
    counts = Counter(commit["author"] for commit in commits)
    ordered = sorted(counts, key=lambda name: (-counts[name], name.lower()))
    colors = {
        name: f"hsl({(index * 137.508) % 360:.0f} 72% 62%)"
        for index, name in enumerate(ordered)
    }

    payload = []
    for commit in commits:
        payload.append(
            {
                "hash": commit["hash"],
                "short": commit["hash"][:8],
                "parents": commit["parents"],
                "author": commit["author"],
                "date": commit["date"],
                "subject": commit["subject"],
                "color": colors[commit["author"]],
            }
        )

    return {
        "title": title,
        "generatedAt": int(time.time()),
        "commits": payload,
        "refs": [ref for ref in collect_refs(repo) if ref["sha"] in known],
    }


def build_sample() -> dict[str, Any]:
    authors = [
        "Avery Stone",
        "Riley Chen",
        "Jordan Lee",
        "Sam Rivera",
        "Casey Brooks",
    ]
    subjects = [
        "bootstrap the project",
        "add user model",
        "wire up the database",
        "fix timezone bug",
        "document the CLI",
        "add onboarding flow",
        "cache API responses",
        "improve error messages",
        "add integration tests",
        "tune the build",
        "fix flaky test",
        "add pagination",
        "refactor the parser",
        "support dark mode",
        "add rate limiting",
        "update dependencies",
        "fix memory leak",
        "add export command",
        "improve accessibility",
        "add metrics",
        "fix race condition",
        "add search index",
        "simplify config",
        "add release notes",
    ]

    base = 1704067200  # 2024-01-01 UTC
    commits: list[dict[str, Any]] = []
    refs: list[dict[str, str]] = []

    def add(subject: str, author: str, date: int, parents: list[str]) -> dict[str, Any]:
        commit_hash = hashlib.sha1(f"orrery-sample-{len(commits)}".encode()).hexdigest()
        commit = {
            "hash": commit_hash,
            "parents": parents,
            "author": author,
            "date": date,
            "subject": subject,
        }
        commits.append(commit)
        return commit

    main: list[dict[str, Any]] = []
    day = 0
    for index in range(70):
        commit = add(
            subjects[index % len(subjects)],
            authors[index % len(authors)],
            base + day * 86400,
            [main[-1]["hash"]] if main else [],
        )
        main.append(commit)
        day += 2

    branch: list[dict[str, Any]] = []
    day = 24
    for index in range(12):
        commit = add(
            subjects[(100 + index) % len(subjects)],
            authors[(index + 2) % len(authors)],
            base + day * 86400,
            [branch[-1]["hash"]] if branch else [main[10]["hash"]],
        )
        branch.append(commit)
        day += 1

    branch_two: list[dict[str, Any]] = []
    day = 60
    for index in range(9):
        commit = add(
            subjects[(200 + index) % len(subjects)],
            authors[(index + 3) % len(authors)],
            base + day * 86400,
            [branch_two[-1]["hash"]] if branch_two else [main[40]["hash"]],
        )
        branch_two.append(commit)
        day += 1

    merge = add(
        "Merge branch 'feature/search'",
        authors[0],
        base + 90 * 86400,
        [main[-1]["hash"], branch_two[-1]["hash"]],
    )

    tail: list[dict[str, Any]] = []
    day = 95
    previous = merge
    for index in range(25):
        commit = add(
            subjects[(300 + index) % len(subjects)],
            authors[(index + 1) % len(authors)],
            base + day * 86400,
            [previous["hash"]],
        )
        tail.append(commit)
        previous = commit
        day += 3

    refs.extend(
        [
            {"sha": previous["hash"], "name": "main", "type": "branch"},
            {"sha": branch[-1]["hash"], "name": "feature/insights", "type": "branch"},
            {"sha": main[45]["hash"], "name": "v1.0.0", "type": "tag"},
        ]
    )

    counts = Counter(commit["author"] for commit in commits)
    ordered = sorted(counts, key=lambda name: (-counts[name], name.lower()))
    colors = {
        name: f"hsl({(index * 137.508) % 360:.0f} 72% 62%)"
        for index, name in enumerate(ordered)
    }
    for commit in commits:
        commit["color"] = colors[commit["author"]]
        commit["short"] = commit["hash"][:8]

    return {
        "title": "Orrery — sample repository",
        "generatedAt": int(time.time()),
        "commits": [
            {key: commit[key] for key in ("hash", "short", "parents", "author", "date", "subject", "color")}
            for commit in commits
        ],
        "refs": refs,
    }


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · Orrery</title>
<style>
  :root {
    color-scheme: dark;
    --bg: #070a14;
    --fg: #e8edf7;
    --muted: #93a1bb;
    --line: rgba(148, 178, 255, 0.16);
    --glass: rgba(12, 18, 34, 0.72);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--fg);
    font: 14px/1.45 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    overflow: hidden;
  }
  #sky {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
    touch-action: none;
    cursor: grab;
  }
  #sky.dragging { cursor: grabbing; }
  button:disabled { opacity: 0.45; cursor: not-allowed; }
  .hud {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    padding: 22px 26px;
    display: flex;
    justify-content: space-between;
    gap: 18px;
    align-items: flex-start;
    pointer-events: none;
  }
  .title { max-width: min(640px, 70vw); }
  .title h1 {
    margin: 0;
    font-size: clamp(20px, 2.4vw, 32px);
    letter-spacing: -0.02em;
    font-weight: 650;
  }
  .title p { margin: 6px 0 0; color: var(--muted); font-size: 13px; }
  .controls {
    display: flex;
    gap: 8px;
    pointer-events: auto;
    flex-wrap: wrap;
    justify-content: flex-end;
  }
  button {
    appearance: none;
    border: 1px solid var(--line);
    background: var(--glass);
    color: var(--fg);
    padding: 9px 13px;
    border-radius: 10px;
    font: inherit;
    font-size: 13px;
    cursor: pointer;
    backdrop-filter: blur(12px);
    transition: border-color 150ms ease, background 150ms ease, transform 150ms ease;
  }
  button:hover:not(:disabled) {
    border-color: rgba(148, 178, 255, 0.42);
    background: rgba(20, 30, 56, 0.86);
  }
  button:active:not(:disabled) { transform: translateY(1px); }
  button:focus-visible { outline: 2px solid #8fb4ff; outline-offset: 2px; }
  .timeline {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    padding: 18px 26px 22px;
    background: linear-gradient(to top, rgba(7, 10, 20, 0.94), rgba(7, 10, 20, 0));
    pointer-events: none;
  }
  .scrub-row { max-width: 1400px; margin: 0 auto; pointer-events: auto; }
  input[type="range"] { width: 100%; accent-color: #7ea6ff; }
  .ticks {
    display: flex;
    justify-content: space-between;
    color: var(--muted);
    font-size: 11px;
    margin-top: 2px;
  }
  .tooltip {
    position: fixed;
    z-index: 10;
    max-width: 320px;
    padding: 11px 13px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: rgba(10, 16, 32, 0.94);
    box-shadow: 0 18px 50px rgba(0, 0, 0, 0.45);
    pointer-events: none;
    backdrop-filter: blur(14px);
  }
  .tooltip .msg { font-weight: 600; margin: 0 0 4px; }
  .tooltip .meta { color: var(--muted); font-size: 12px; }
  .tooltip .refs { margin-top: 6px; color: #9fc0ff; font-size: 11px; }
  .hint {
    position: fixed;
    left: 26px;
    bottom: 92px;
    color: rgba(147, 161, 187, 0.75);
    font-size: 12px;
    pointer-events: none;
  }
  .empty {
    position: fixed;
    inset: 0;
    display: grid;
    place-items: center;
    color: var(--muted);
  }
  @media (max-width: 720px) {
    .hud { padding: 16px; }
    .title { max-width: 62vw; }
    .title p { font-size: 12px; }
    .controls button { padding: 8px 10px; font-size: 12px; }
    .hint { display: none; }
  }
</style>
</head>
<body>
<canvas id="sky" aria-label="Interactive visualization of the repository history"></canvas>
<div class="hud">
  <div class="title">
    <h1>__TITLE__</h1>
    <p>__COUNT__ commits · __AUTHORS__ authors · __REFLABEL__</p>
  </div>
  <div class="controls">
    <button id="play" type="button">Play history</button>
    <button id="reset" type="button">Reset view</button>
    <button id="export" type="button">Save image</button>
  </div>
</div>
<div class="timeline">
  <div class="scrub-row">
    <input id="scrub" type="range" min="0" max="1000" value="0" step="1" aria-label="History timeline">
    <div class="ticks"><span id="tickStart"></span><span id="tickMid"></span><span id="tickEnd"></span></div>
  </div>
</div>
<div id="tooltip" class="tooltip" hidden></div>
<div class="hint">Drag to pan · Scroll to zoom · Hover a commit · Space plays</div>
<div id="empty" class="empty" hidden><p>This repository has no commits yet.</p></div>
<script type="application/json" id="data">__DATA__</script>
<script>
(() => {
  "use strict";

  const data = JSON.parse(document.getElementById("data").textContent);
  const commits = data.commits || [];
  const byHash = new Map(commits.map((commit) => [commit.hash, commit]));
  const canvas = document.getElementById("sky");
  const ctx = canvas.getContext("2d");
  const tooltip = document.getElementById("tooltip");
  const scrub = document.getElementById("scrub");
  const playBtn = document.getElementById("play");
  const resetBtn = document.getElementById("reset");
  const exportBtn = document.getElementById("export");
  const emptyEl = document.getElementById("empty");

  if (commits.length === 0) {
    emptyEl.hidden = false;
    scrub.disabled = true;
    playBtn.disabled = true;
    resetBtn.disabled = true;
    exportBtn.disabled = true;
    return;
  }

  const W = 1600;
  const H = 1000;
  const state = { progress: 0, hover: null, dpr: 1 };
  const view = { k: 1, ox: 0, oy: 0 };
  let dirty = true;
  let playing = false;
  let drag = null;

  const counts = new Map();
  for (const commit of commits) {
    counts.set(commit.author, (counts.get(commit.author) || 0) + 1);
  }
  const authors = [...counts.keys()].sort(
    (a, b) => counts.get(b) - counts.get(a) || a.localeCompare(b)
  );
  const displayAuthors = authors.slice(0, 18);
  const slotOf = new Map(displayAuthors.map((name, index) => [name, index]));
  const OTHER_SLOT = displayAuthors.length;
  const OTHER_COLOR = "hsl(220 12% 66%)";

  const minT = Math.min(...commits.map((commit) => commit.date));
  const maxT = Math.max(...commits.map((commit) => commit.date));
  const span = Math.max(1, maxT - minT);
  const marginX = 90;
  const marginTop = 70;
  const marginBottom = 180;
  const plotW = W - marginX * 2;
  const rowH = Math.max(
    20,
    Math.min(96, (H - marginTop - marginBottom) / Math.max(1, displayAuthors.length + 1))
  );

  const hash01 = (value) => {
    let hash = 2166136261;
    for (let index = 0; index < value.length; index += 1) {
      hash ^= value.charCodeAt(index);
      hash = Math.imul(hash, 16777619);
    }
    return ((hash >>> 0) % 10000) / 10000;
  };

  for (const commit of commits) {
    const slot = slotOf.has(commit.author) ? slotOf.get(commit.author) : OTHER_SLOT;
    const x = marginX + ((commit.date - minT) / span) * plotW;
    const baseY = marginTop + slot * rowH + rowH / 2;
    commit.x = x;
    commit.y = baseY + (hash01(commit.hash) - 0.5) * rowH * 0.55;
    commit.displayColor = slotOf.has(commit.author) ? commit.color : OTHER_COLOR;
  }

  const stars = Array.from({ length: 170 }, () => ({
    x: Math.random() * W,
    y: Math.random() * H,
    r: 0.3 + Math.random() * 1.1,
    a: 0.12 + Math.random() * 0.45
  }));

  function resetView() {
    const cw = canvas.clientWidth || window.innerWidth;
    const ch = canvas.clientHeight || window.innerHeight;
    const k = Math.min(cw / W, ch / H) * 0.92;
    view.k = k;
    view.ox = (cw - W * k) / 2;
    view.oy = (ch - H * k) / 2;
  }

  function resize() {
    state.dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.floor(canvas.clientWidth * state.dpr));
    canvas.height = Math.max(1, Math.floor(canvas.clientHeight * state.dpr));
    resetView();
    dirty = true;
  }

  function draw() {
    const cw = canvas.clientWidth;
    const ch = canvas.clientHeight;
    if (!cw || !ch) return;
    ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
    ctx.clearRect(0, 0, cw, ch);
    ctx.fillStyle = "#070a14";
    ctx.fillRect(0, 0, cw, ch);
    ctx.save();
    ctx.translate(view.ox, view.oy);
    ctx.scale(view.k, view.k);
    drawWorld(ctx);
    ctx.restore();
    dirty = false;
  }

  function drawWorld(ctx) {
    for (const star of stars) {
      ctx.beginPath();
      ctx.arc(star.x, star.y, star.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(180, 200, 255, ${star.a})`;
      ctx.fill();
    }

    const threshold = minT + state.progress * span;
    const visible = commits.filter((commit) => commit.date <= threshold);
    const visibleSet = new Set(visible.map((commit) => commit.hash));

    ctx.lineWidth = 1;
    ctx.strokeStyle = "rgba(120, 170, 255, 0.14)";
    for (const commit of visible) {
      for (const parent of commit.parents) {
        if (!visibleSet.has(parent)) continue;
        const parentCommit = byHash.get(parent);
        if (!parentCommit) continue;
        ctx.beginPath();
        ctx.moveTo(commit.x, commit.y);
        ctx.lineTo(parentCommit.x, parentCommit.y);
        ctx.stroke();
      }
    }

    for (const commit of visible) {
      const recent = commit.date > maxT - span * 0.1;
      const radius = recent ? 4 : 2.8;
      ctx.globalAlpha = 0.16;
      ctx.fillStyle = commit.displayColor;
      ctx.beginPath();
      ctx.arc(commit.x, commit.y, radius * 2.7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.fillStyle = commit.displayColor;
      ctx.beginPath();
      ctx.arc(commit.x, commit.y, radius, 0, Math.PI * 2);
      ctx.fill();
    }

    if (state.hover) {
      ctx.strokeStyle = "rgba(255, 255, 255, 0.9)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(state.hover.x, state.hover.y, 10, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.font = '500 11px ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif';
    for (const ref of data.refs || []) {
      const tip = byHash.get(ref.sha);
      if (!tip || tip.date > threshold) continue;
      const label = `${ref.type === "tag" ? "tag " : ""}${ref.name}`;
      const text = label.length > 24 ? `${label.slice(0, 23)}…` : label;
      const width = ctx.measureText(text).width + 12;
      let x = tip.x + 10;
      let y = tip.y - 10;
      if (x + width > W - 8) x = tip.x - width - 10;
      ctx.fillStyle = "rgba(7, 10, 20, 0.78)";
      ctx.fillRect(x - 5, y - 11, width, 17);
      ctx.fillStyle = ref.type === "tag" ? "rgba(255, 210, 120, 0.95)" : "rgba(160, 200, 255, 0.95)";
      ctx.fillText(text, x, y);
    }

    const axisY = H - 95;
    ctx.strokeStyle = "rgba(140, 170, 255, 0.18)";
    ctx.beginPath();
    ctx.moveTo(marginX, axisY);
    ctx.lineTo(W - marginX, axisY);
    ctx.stroke();

    ctx.font = '11px ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif';
    ctx.fillStyle = "rgba(160, 180, 220, 0.62)";
    ctx.textAlign = "center";
    for (let index = 0; index <= 8; index += 1) {
      const time = minT + (span * index) / 8;
      const x = marginX + (plotW * index) / 8;
      ctx.strokeStyle = "rgba(140, 170, 255, 0.28)";
      ctx.beginPath();
      ctx.moveTo(x, axisY);
      ctx.lineTo(x, axisY + 6);
      ctx.stroke();
      ctx.fillText(new Date(time).toLocaleDateString(undefined, { year: "numeric" }), x, axisY + 24);
    }
    ctx.textAlign = "left";
  }

  function showTooltip(commit, clientX, clientY) {
    const refs = (data.refs || []).filter((ref) => ref.sha === commit.hash);
    const date = new Date(commit.date * 1000).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric"
    });
    tooltip.replaceChildren();
    const message = document.createElement("p");
    message.className = "msg";
    message.textContent = commit.subject;
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = `${commit.author} · ${date} · ${commit.short}`;
    tooltip.append(message, meta);
    if (refs.length > 0) {
      const refsEl = document.createElement("div");
      refsEl.className = "refs";
      refsEl.textContent = refs
        .map((ref) => `${ref.type === "tag" ? "tag " : ""}${ref.name}`)
        .join(" · ");
      tooltip.append(refsEl);
    }
    tooltip.hidden = false;
    moveTooltip(clientX, clientY);
  }

  function moveTooltip(clientX, clientY) {
    const pad = 14;
    const rect = tooltip.getBoundingClientRect();
    let left = clientX + 16;
    let top = clientY + 16;
    if (left + rect.width > window.innerWidth - pad) left = clientX - rect.width - 16;
    if (top + rect.height > window.innerHeight - pad) top = clientY - rect.height - 16;
    tooltip.style.left = `${Math.max(pad, left)}px`;
    tooltip.style.top = `${Math.max(pad, top)}px`;
  }

  canvas.addEventListener("pointermove", (event) => {
    const rect = canvas.getBoundingClientRect();
    const mx = event.clientX - rect.left;
    const my = event.clientY - rect.top;

    if (drag) {
      view.ox = drag.ox + (event.clientX - drag.x);
      view.oy = drag.oy + (event.clientY - drag.y);
      dirty = true;
      return;
    }

    const worldX = (mx - view.ox) / view.k;
    const worldY = (my - view.oy) / view.k;
    let best = null;
    let bestDistance = 18;
    for (const commit of commits) {
      if (commit.date > minT + state.progress * span) continue;
      const distance = Math.hypot(commit.x - worldX, commit.y - worldY);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = commit;
      }
    }

    if (best !== state.hover) {
      state.hover = best;
      dirty = true;
      if (best) showTooltip(best, event.clientX, event.clientY);
      else tooltip.hidden = true;
    } else if (best) {
      moveTooltip(event.clientX, event.clientY);
    }
  });

  canvas.addEventListener("pointerdown", (event) => {
    canvas.setPointerCapture(event.pointerId);
    canvas.classList.add("dragging");
    drag = {
      x: event.clientX,
      y: event.clientY,
      ox: view.ox,
      oy: view.oy
    };
  });

  const endDrag = (event) => {
    if (!drag) return;
    drag = null;
    canvas.classList.remove("dragging");
    if (event.pointerId !== undefined && canvas.hasPointerCapture(event.pointerId)) {
      canvas.releasePointerCapture(event.pointerId);
    }
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  canvas.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const mx = event.clientX - rect.left;
      const my = event.clientY - rect.top;
      const factor = Math.exp(-event.deltaY * 0.0015);
      const nextK = Math.min(8, Math.max(0.2, view.k * factor));
      const worldX = (mx - view.ox) / view.k;
      const worldY = (my - view.oy) / view.k;
      view.k = nextK;
      view.ox = mx - worldX * nextK;
      view.oy = my - worldY * nextK;
      dirty = true;
    },
    { passive: false }
  );

  function setPlaying(next) {
    playing = next;
    playBtn.textContent = playing ? "Pause" : "Play history";
    dirty = true;
  }

  function togglePlay() {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (state.progress >= 1) state.progress = 0;
    setPlaying(true);
  }

  playBtn.addEventListener("click", togglePlay);
  resetBtn.addEventListener("click", () => {
    resetView();
    dirty = true;
  });
  scrub.addEventListener("input", () => {
    setPlaying(false);
    state.progress = Number(scrub.value) / 1000;
    dirty = true;
  });

  function slug(value) {
    return (value || "orrery").replace(/[^\w.-]+/g, "-").replace(/^-+|-+$/g, "") || "orrery";
  }

  function exportPNG() {
    const cw = 2400;
    const ch = 1500;
    const out = document.createElement("canvas");
    out.width = cw;
    out.height = ch;
    const outCtx = out.getContext("2d");
    const previous = state.progress;
    state.progress = 1;

    const k = Math.min(cw / W, ch / H) * 0.9;
    const ox = (cw - W * k) / 2;
    const oy = (ch - H * k) / 2;
    outCtx.fillStyle = "#070a14";
    outCtx.fillRect(0, 0, cw, ch);
    outCtx.save();
    outCtx.translate(ox, oy);
    outCtx.scale(k, k);
    drawWorld(outCtx);
    outCtx.restore();

    state.progress = previous;
    dirty = true;

    out.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${slug(data.title)}.png`;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, "image/png");
  }

  exportBtn.addEventListener("click", exportPNG);

  window.addEventListener("keydown", (event) => {
    if (event.target instanceof HTMLInputElement) return;
    if (event.code === "Space") {
      event.preventDefault();
      togglePlay();
    } else if (event.key === "r" || event.key === "R") {
      resetView();
      dirty = true;
    } else if (event.key === "e" || event.key === "E") {
      exportPNG();
    }
  });

  window.addEventListener("resize", resize);

  document.getElementById("tickStart").textContent = new Date(minT * 1000).toLocaleDateString(undefined, {
    year: "numeric"
  });
  document.getElementById("tickMid").textContent = new Date(((minT + maxT) / 2) * 1000).toLocaleDateString(undefined, {
    year: "numeric"
  });
  document.getElementById("tickEnd").textContent = new Date(maxT * 1000).toLocaleDateString(undefined, {
    year: "numeric"
  });

  resize();
  requestAnimationFrame(function loop() {
    if (playing) {
      state.progress = Math.min(1, state.progress + 0.0045);
      if (state.progress >= 1) setPlaying(false);
      scrub.value = String(Math.round(state.progress * 1000));
      dirty = true;
    }
    if (dirty) draw();
    requestAnimationFrame(loop);
  });
})();
</script>
</body>
</html>
"""


def render_html(data: dict[str, Any]) -> str:
    title = html.escape(data["title"], quote=True)
    author_count = len({commit["author"] for commit in data["commits"]})
    ref_count = len(data["refs"])
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return (
        TEMPLATE.replace("__TITLE__", title)
        .replace("__COUNT__", f"{len(data['commits']):,}")
        .replace("__AUTHORS__", f"{author_count:,}")
        .replace("__REFLABEL__", f"{ref_count:,} refs")
        .replace("__DATA__", payload)
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="orrery",
        description="Turn a git repository into a shareable, animated history orrery.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="path to the git repository (default: current directory)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="output HTML path (default: orrery.html in the current directory)",
    )
    parser.add_argument("--title", help="page title (default: repository name)")
    parser.add_argument(
        "--max-commits",
        type=int,
        default=2000,
        help="maximum commits to include (default: 2000)",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="generate the built-in demo instead of reading a repository",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_commits < 1:
        print("error: --max-commits must be at least 1", file=sys.stderr)
        return 2

    try:
        if args.sample:
            data = build_sample()
            data["title"] = args.title or data["title"]
        else:
            repo = Path(args.path).expanduser().resolve()
            try:
                run_git(repo, "rev-parse", "--is-inside-work-tree")
            except GitError:
                raise GitError(f"{repo} is not a git repository") from None
            data = build_data(repo, args.title or repo.name, args.max_commits)

        output = Path(args.output).expanduser() if args.output else Path("orrery.html")
        output.write_text(render_html(data), encoding="utf-8")
    except GitError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Wrote {output} "
        f"({len(data['commits']):,} commits, {len(data['refs']):,} refs)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())