"""The drawing widget: paint states on the grid (initial world, Draw option). See DESIGN.md.

A Streamlit custom component (st.components.v2, inline HTML/CSS/JS, no build step). It only
shows the grid and reports strokes; what a stroke does is `run_logic.apply_strokes`, plain
Python with its own tests, because AppTest cannot run the component's JavaScript.

Data down (every rerun): the grid as one string of symbols, row by row, the state colours and
names, the brush, the cell size and `ack`, the number of the last stroke Python has applied.
Up: state `brush` (the chosen state index) and trigger `stroke`
({"strokes": [{"seq": n, "state": i, "cells": [flat indices]}, ...]}), sent when the pointer is
released or a key paints. It holds every stroke Python has not acknowledged yet, because
Streamlit keeps only the latest trigger value: quick strokes (Shift + arrow keys, one stroke per
key) would otherwise be lost. Strokes the browser has sent but Python has not applied yet are
painted again over new data, so a quick second stroke does not flicker away.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import streamlit as st

from cellab.model import Automaton
from cellab.ui.run_logic import GRID_LINE, LINE_MIN_CELL_PX, cell_size

HTML = """
<div class="cl-draw">
  <div class="cl-brushes" role="group" aria-label="Paint with"></div>
  <div class="cl-pan">
    <div class="cl-frame">
      <canvas tabindex="0"></canvas>
      <div class="cl-cursor" aria-hidden="true"></div>
    </div>
  </div>
  <div class="cl-status" aria-live="polite"></div>
</div>
"""

CSS = """
.cl-draw { font-family: var(--st-font); color: var(--st-text-color); }
.cl-brushes { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.25rem 0 0.5rem; }
/* each brush is a stain bottle: a dropper bulb on a small glass bottle filled with the state's
   colour; the chosen one is lifted out of the rack */
.cl-brush {
  display: inline-flex; align-items: flex-end; gap: 0.5rem; min-height: 2.75rem;
  padding: 0.55rem 0.75rem 0.35rem; font: inherit; color: inherit; cursor: pointer;
  background: transparent; border: 1px solid transparent; border-radius: var(--st-base-radius);
}
.cl-brush:hover { border-color: var(--st-border-color); }
.cl-brush[aria-pressed="true"] {
  border-color: var(--st-primary-color); box-shadow: inset 0 0 0 1px var(--st-primary-color);
  font-weight: 700;
}
.cl-brush .cl-swatch {
  position: relative; width: 0.95rem; height: 1.3rem; border: 1px solid #7A8094;
  border-radius: 0.2rem 0.2rem 0.35rem 0.35rem;
  box-shadow: inset 0.2rem 0 0.15rem -0.1rem rgba(255, 255, 255, 0.6);
  transition: translate 0.15s ease-out;
}
.cl-brush .cl-swatch::before {
  content: ""; position: absolute; left: 50%; bottom: 100%; translate: -50% 0;
  width: 0.55rem; height: 0.5rem; border-radius: 50% 50% 0.1rem 0.1rem; background: #2E2A5C;
}
.cl-brush[aria-pressed="true"] .cl-swatch { translate: 0 -0.25rem; }
@media (prefers-reduced-motion: reduce) { .cl-brush .cl-swatch { transition: none; } }
.cl-brush:focus-visible, canvas:focus-visible {
  outline: 2px solid var(--st-primary-color); outline-offset: 2px;
}
.cl-swatch {
  display: inline-block; width: 0.95em; height: 0.95em; border: 1px solid #7A8094;
  border-radius: 2px;
}
.cl-brush kbd { font-family: var(--st-code-font); font-size: 0.8em; color: #5C6178; }
/* the grid lies on a glass slide: the glass is a layer behind the frame, so the frame (and the
   cursor, placed in percentages of it) keeps the canvas's exact size */
.cl-frame { position: relative; width: fit-content; max-width: calc(100% - 1.4rem);
  margin: 1.1rem auto; line-height: 0; }
.cl-frame::before { content: ""; position: absolute; inset: -0.65rem; z-index: -1;
  border: 1px solid #B9C3D2; border-radius: 4px;
  background: linear-gradient(120deg, #DCE6EE, #F2F6F9 38%, #E3EBF1 62%, #D3DEE8);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), 0 0.15rem 0.5rem rgba(46, 42, 92, 0.16); }
.cl-draw { position: relative; z-index: 0; }
canvas {
  display: block; max-width: 100%; max-height: calc(100vh - 29rem); width: auto; height: auto;
  image-rendering: pixelated; cursor: crosshair; touch-action: none;
}
/* a very long, thin world: cells of a size to paint on, in a frame that scrolls */
.cl-long .cl-pan { overflow: auto; max-height: calc(100vh - 25rem); min-height: 4.5rem;
  scrollbar-gutter: stable; }
.cl-long .cl-frame { max-width: none; margin: 1.1rem auto; border: 0 solid transparent;
  border-width: 0 0.7rem; }
.cl-long canvas { max-width: none; max-height: none; }
.cl-cursor {
  position: absolute; display: none; pointer-events: none;
  outline: 2px solid var(--st-primary-color); box-shadow: 0 0 0 2px #FFFFFF;
}
.cl-status { min-height: 1.3em; color: #5C6178; font-size: 0.875rem; text-align: center; }
"""

JS = """
const views = new WeakMap();
const THIN = 48;  // pixels: a world whose short side is under this, drawn whole, is too thin
const LONG_CELL = 16;  // pixels per cell then; 1000 cells stay under the limit for a canvas

function rgb(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
}

export default function (component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component;
  const root = parentElement.querySelector(".cl-draw");
  if (!root) return;
  const canvas = root.querySelector("canvas");
  const pan = root.querySelector(".cl-pan");
  const cursorBox = root.querySelector(".cl-cursor");
  const brushes = root.querySelector(".cl-brushes");
  const status = root.querySelector(".cl-status");

  let v = views.get(parentElement);
  if (!v) {
    v = { pending: [], seq: 0, stroke: null, last: null, cursor: null, deferred: null };
    views.set(parentElement, v);
  }
  v.send = setTriggerValue;
  v.keep = setStateValue;

  function drawCell(x, y) {
    const ctx = canvas.getContext("2d");
    const c = v.cell;
    ctx.fillStyle = v.colors[v.cells[y * v.w + x]];
    ctx.fillRect(x * c, y * c, c, c);
    if (v.lines) {
      // the same hairlines as the grid image: every cell's top and left edge, plus the far edges
      ctx.fillStyle = v.line;
      ctx.fillRect(x * c, y * c, c, 1);
      ctx.fillRect(x * c, y * c, 1, c);
      if (x === v.w - 1) ctx.fillRect(canvas.width - 1, y * c, 1, c);
      if (y === v.h - 1) ctx.fillRect(x * c, canvas.height - 1, c, 1);
    }
  }

  function fitCell() {
    // whole pixels per cell that fit the column and the window, so hairlines stay crisp
    // (a canvas scaled down by the browser draws them unevenly)
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const room = Math.max(12 * rem, window.innerHeight - 27 * rem);
    const width = root.clientWidth || v.w * v.maxCell;
    const across = Math.floor(width / v.w), down = Math.floor(room / v.h);
    const fit = Math.max(1, Math.min(v.maxCell, across, down));
    // whole, a world of 1000 x 1 is a line under a pixel thick: let its long side scroll
    const larger = Math.min(LONG_CELL, Math.max(across, down));
    v.long = Math.min(v.w, v.h) * fit < THIN && larger > fit;
    return v.long ? larger : fit;
  }

  function drawAll() {
    v.cell = fitCell();
    v.lines = v.cell >= v.lineMin;
    root.classList.toggle("cl-long", v.long);
    const { w, h, cell } = v;
    canvas.width = w * cell;
    canvas.height = h * cell;
    const off = document.createElement("canvas");
    off.width = w;
    off.height = h;
    const octx = off.getContext("2d");
    const img = octx.createImageData(w, h);
    const rgbs = v.colors.map(rgb);
    for (let i = 0; i < w * h; i++) {
      const p = rgbs[v.cells[i]] || [0, 0, 0];
      img.data[4 * i] = p[0];
      img.data[4 * i + 1] = p[1];
      img.data[4 * i + 2] = p[2];
      img.data[4 * i + 3] = 255;
    }
    octx.putImageData(img, 0, 0);
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(off, 0, 0, w * cell, h * cell);
    if (v.lines) {
      ctx.fillStyle = v.line;
      for (let x = 0; x < w; x++) ctx.fillRect(x * cell, 0, 1, canvas.height);
      for (let y = 0; y < h; y++) ctx.fillRect(0, y * cell, canvas.width, 1);
      ctx.fillRect(canvas.width - 1, 0, 1, canvas.height);
      ctx.fillRect(0, canvas.height - 1, canvas.width, 1);
    }
    if (v.long && v.centred !== w + "x" + h) {  // patterns are placed in the centre
      pan.scrollLeft = (pan.scrollWidth - pan.clientWidth) / 2;
      pan.scrollTop = (pan.scrollHeight - pan.clientHeight) / 2;
    }
    v.centred = w + "x" + h;
  }

  function applyStroke(s) {
    for (const i of s.cells) if (i >= 0 && i < v.cells.length) v.cells[i] = s.state;
  }

  function load(d) {
    v.w = d.width;
    v.h = d.height;
    v.maxCell = d.cell;
    v.lineMin = d.line_min;
    v.line = d.line;
    v.colors = d.colors;
    v.names = d.names;
    const index = {};
    d.symbols.split("").forEach((s, i) => { index[s] = i; });
    v.cells = new Uint8Array(d.width * d.height);
    for (let i = 0; i < v.cells.length; i++) v.cells[i] = index[d.grid[i]] || 0;
    // strokes sent but not applied by Python yet are painted again
    v.pending = v.pending.filter((s) => s.seq > d.ack);
    v.pending.forEach(applyStroke);
    v.seq = Math.max(v.seq, d.ack);
    drawAll();
    placeCursor();
  }

  function setBrush(i, tell) {
    if (i < 0 || i >= v.names.length) return;
    v.brush = i;
    brushes.querySelectorAll("button").forEach((b, j) => {
      b.setAttribute("aria-pressed", j === i ? "true" : "false");
    });
    if (tell) v.keep("brush", i);
  }

  function buildBrushes(d) {
    brushes.textContent = "";
    d.names.forEach((name, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "cl-brush";
      const sw = document.createElement("span");
      sw.className = "cl-swatch";
      sw.style.background = d.colors[i];
      b.append(sw, document.createTextNode(name));
      if (i < 9) {
        const k = document.createElement("kbd");
        k.textContent = String(i + 1);
        b.append(k);
        b.title = name + " (key " + (i + 1) + ")";
      }
      b.onclick = () => setBrush(i, true);
      brushes.append(b);
    });
  }

  function cellAt(e) {
    const r = canvas.getBoundingClientRect();
    const x = Math.floor(((e.clientX - r.left) / r.width) * v.w);
    const y = Math.floor(((e.clientY - r.top) / r.height) * v.h);
    return [Math.min(v.w - 1, Math.max(0, x)), Math.min(v.h - 1, Math.max(0, y))];
  }

  function paintCell(x, y) {
    const i = y * v.w + x;
    v.stroke.cells.add(i);
    if (v.cells[i] !== v.stroke.state) {
      v.cells[i] = v.stroke.state;
      drawCell(x, y);
    }
  }

  function paintLine(x0, y0, x1, y1) {
    // Bresenham: a fast drag still paints every cell it crosses
    const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0);
    const sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    let err = dx + dy;
    for (;;) {
      paintCell(x0, y0);
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += sx; }
      if (e2 <= dx) { err += dx; y0 += sy; }
    }
  }

  function startStroke() {
    v.stroke = { state: v.brush, cells: new Set() };
  }

  function endStroke() {
    const s = v.stroke;
    v.stroke = null;
    v.last = null;
    if (s && s.cells.size) {
      v.seq += 1;
      const sent = { seq: v.seq, state: s.state, cells: Array.from(s.cells) };
      v.pending.push(sent);
      // every stroke not acknowledged yet: Streamlit keeps only the latest trigger value
      v.send("stroke", { strokes: v.pending.slice() });
    }
    if (v.deferred) {
      const d = v.deferred;
      v.deferred = null;
      load(d);
    }
  }

  function placeCursor() {
    if (!v.cursor || !v.focused) {
      cursorBox.style.display = "none";
      return;
    }
    const [x, y] = v.cursor;
    cursorBox.style.display = "block";
    cursorBox.style.left = (100 * x) / v.w + "%";
    cursorBox.style.top = (100 * y) / v.h + "%";
    cursorBox.style.width = 100 / v.w + "%";
    cursorBox.style.height = 100 / v.h + "%";
    status.textContent = "Row " + (y + 1) + ", column " + (x + 1) + ": " +
      v.names[v.cells[y * v.w + x]] + ". Painting with " + v.names[v.brush] + ".";
  }

  // --- render this run's data -----------------------------------------------------------
  if (v.namesKey !== d_key(data)) {
    buildBrushes(data);
    v.namesKey = d_key(data);
  }
  if (v.stroke) {
    v.deferred = data;  // never redraw under the pointer; loaded when the stroke ends
  } else {
    load(data);
  }
  setBrush(data.brush, false);
  canvas.setAttribute("aria-label", "Drawing grid, " + data.width + " by " + data.height +
    " cells. Arrow keys move, Space paints, Shift with an arrow paints while moving, " +
    "number keys choose the state.");

  // --- events (assigned, not added, so reruns do not stack handlers) ----------------------
  canvas.onpointerdown = (e) => {
    if (e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    startStroke();
    const [x, y] = cellAt(e);
    paintCell(x, y);
    v.last = [x, y];
  };
  canvas.onpointermove = (e) => {
    if (!v.stroke || !v.last) return;
    const [x, y] = cellAt(e);
    if (x === v.last[0] && y === v.last[1]) return;
    paintLine(v.last[0], v.last[1], x, y);
    v.last = [x, y];
  };
  if (!v.observer) {
    let width = root.clientWidth;
    v.observer = new ResizeObserver(() => {
      if (root.clientWidth !== width && !v.stroke && v.cells) {
        width = root.clientWidth;
        drawAll();
      }
    });
    v.observer.observe(root);
  }

  canvas.onpointerup = endStroke;
  canvas.onpointercancel = endStroke;
  canvas.onfocus = () => {
    v.focused = true;
    if (!v.cursor) v.cursor = [Math.floor(v.w / 2), Math.floor(v.h / 2)];
    placeCursor();
  };
  canvas.onblur = () => {
    v.focused = false;
    cursorBox.style.display = "none";
    status.textContent = "";
  };
  canvas.onkeydown = (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (!v.cursor) v.cursor = [Math.floor(v.w / 2), Math.floor(v.h / 2)];
    let [x, y] = v.cursor;
    if (moves[e.key]) {
      x = Math.min(v.w - 1, Math.max(0, x + moves[e.key][0]));
      y = Math.min(v.h - 1, Math.max(0, y + moves[e.key][1]));
      v.cursor = [x, y];
      if (e.shiftKey) {
        startStroke();
        paintCell(x, y);
        endStroke();
      }
    } else if (e.key === " " || e.key === "Enter") {
      startStroke();
      paintCell(x, y);
      endStroke();
    } else if (/^[1-9]$/.test(e.key)) {
      setBrush(Number(e.key) - 1, true);
    } else {
      return;
    }
    e.preventDefault();
    placeCursor();
    if (v.long) cursorBox.scrollIntoView({ block: "nearest", inline: "nearest" });
  };

  return () => {
    if (v.observer) v.observer.disconnect();
    views.delete(parentElement);
  };
}

function d_key(d) {
  // the brushes are rebuilt only when the states change
  return d.names.join("\\n") + "|" + d.colors.join(",");
}
"""

_DRAW = st.components.v2.component("cellab_draw", html=HTML, css=CSS, js=JS)


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def draw_widget(
    automaton: Automaton,
    world: np.ndarray,
    brush: int,
    ack: int,
    *,
    key: str,
    on_stroke: Callable[[], None],
    on_brush: Callable[[], None],
) -> None:
    """Show `world` for painting. `on_stroke` runs (before the script) after each stroke; it
    reads st.session_state[key].stroke. The chosen state is st.session_state[key].brush."""
    symbols = "".join(s.symbol for s in automaton.states)
    height, width = world.shape
    cell = cell_size(width)  # the largest cell; the browser shrinks it to fit the column
    _DRAW(
        key=key,
        data={
            "grid": np.frombuffer(symbols.encode("ascii"), np.uint8)[world].tobytes().decode(),
            "width": width,
            "height": height,
            "cell": cell,
            "line_min": LINE_MIN_CELL_PX,
            "line": _hex(GRID_LINE),
            "symbols": symbols,
            "colors": [s.color for s in automaton.states],
            "names": [s.name for s in automaton.states],
            "brush": brush,
            "ack": ack,
        },
        default={"brush": brush},
        on_brush_change=on_brush,
        on_stroke_change=on_stroke,
    )
