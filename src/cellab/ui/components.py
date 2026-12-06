"""Reusable pieces of the Streamlit GUI: page styling, definition summary, validation messages."""

from __future__ import annotations

import html

import streamlit as st

from cellab.model import Automaton, ValidationResult, describe_rule
from cellab.model.describe import describe_grid, describe_neighborhood

# Only what the theme in .streamlit/config.toml cannot do.
CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Patrick+Hand&display=swap");
[data-testid="stMainBlockContainer"] { padding-top: 4.25rem; }
.cl-step { display: flex; align-items: baseline; gap: 0.6rem; margin: 1.25rem 0 0.25rem;
  padding-top: 1.25rem; border-top: 1px solid #D5DAE3;
  font-size: 1.35rem; font-weight: 700; line-height: 1.2; }
.cl-step.cl-first { border-top: none; padding-top: 0; }
.st-key-stage { background: #FFFFFF; border: 1px solid #D5DAE3; border-radius: 6px;
  padding: 1.1rem 1.25rem 1rem; }
.cl-stage-head { display: flex; justify-content: space-between; align-items: baseline;
  gap: 1rem; margin-bottom: 0.25rem; }
.cl-stage-head .cl-name { font-weight: 700; font-size: 1.15rem; }
.cl-stage-head .cl-gen { color: #5C6178; font-variant-numeric: tabular-nums; }
.cl-counts { color: #5C6178; font-size: 0.9rem; font-variant-numeric: tabular-nums; }
.cl-counts .cl-swatch { margin-left: 0.9em; }
.cl-counts .cl-swatch:first-of-type { margin-left: 0.35em; }
.cl-counts b { color: #2E2A5C; font-weight: 700; margin-left: 0.25em; }
.cl-step-n { font-weight: 400; color: #5C6178; min-width: 1ch; }
.cl-swatch {
  display: inline-block; width: 0.95em; height: 0.95em; margin-right: 0.45em;
  border: 1px solid #7A8094; border-radius: 2px; vertical-align: -0.12em;
}
.cl-facts { display: grid; grid-template-columns: max-content 1fr; gap: 0.25rem 1.25rem;
  margin: 0.5rem 0 1rem; padding: 0; }
.cl-facts dt, .cl-facts dd { margin: 0 !important; padding: 0 !important; }
.cl-facts dt { color: #5C6178; }
.cl-facts { margin-left: 0 !important; padding-left: 0 !important; }
textarea[aria-label="Definition (JSON)"] {
  font-family: "Atkinson Hyperlegible Mono", monospace; font-size: 0.85rem; }
/* the grid fits the window, so the playback controls under it stay in view */
img.cl-grid { display: block; margin: 0.4rem auto; width: auto; height: auto; max-width: 100%;
  max-height: calc(100vh - 27rem); min-height: 12rem; object-fit: contain;
  image-rendering: pixelated; }
.cl-legend { color: #5C6178; font-size: 0.875rem; }
/* Known automata (Lab) and saved runs (Saved runs shelf) as petri dishes seen from above:
   each radio option is a dish (glass rim, amber agar, a culture grown in it) with its name
   under it. The radio's circle is hidden; the selected dish gets an accent ring. Cultures:
   definition_panel.dish_css and run_panel._shelf_dish_css. */
:is(.st-key-preset_id, .st-key-open_choice) { width: 100% !important; }
:is(.st-key-preset_id, .st-key-open_choice) [role=radiogroup] { display: grid; width: 100%;
  grid-template-columns: repeat(auto-fill, minmax(6.75rem, 1fr)); gap: 0.6rem 0.4rem; }
:is(.st-key-preset_id, .st-key-open_choice) [role=radiogroup] > div { margin: 0; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption] {
  display: flex; flex-direction: column; align-items: center; gap: 0.55rem; width: 100%;
  margin: 0; padding: 0.45rem 0.2rem 0.4rem;
  border-radius: 6px; cursor: pointer; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption] > div {
  display: block; }
:is(.st-key-preset_id, .st-key-open_choice)
  label[data-testid=stRadioOption] > div > div:not([data-testid]) {
  display: none; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption]::before {
  content: ""; display: block; width: 5.5rem; aspect-ratio: 1; border-radius: 50%;
  background:
    radial-gradient(circle closest-side, transparent 80%, rgba(255, 255, 255, 0.85) 82%,
      #DCE1EA 85%, #F7F8FB 89%, #FFFFFF 93%, #C4CBD8 100%),
    radial-gradient(circle at 34% 28%, rgba(255, 255, 255, 0.55), transparent 32%),
    var(--culture, none) center / 100% no-repeat,
    radial-gradient(circle closest-side, #F6EBCB 0%, #F0DFB4 70%, #E6CF98 80%);
  image-rendering: pixelated;
  box-shadow: 0 0 0 1px #C4CBD8, 0 0.2rem 0.5rem rgba(46, 42, 92, 0.12);
  transition: box-shadow 0.15s ease-out; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption]:hover::before {
  box-shadow: 0 0 0 1px #7A8094, 0 0.3rem 0.7rem rgba(46, 42, 92, 0.18); }
:is(.st-key-preset_id, .st-key-open_choice) label[data-selected]::before {
  box-shadow: 0 0 0 2px #F3F5F8, 0 0 0 4px #1F5FA6, 0 0.3rem 0.7rem rgba(46, 42, 92, 0.18); }
:is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption] p {
  margin: 0; text-align: center; color: #5C6178; line-height: 1.25; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-selected] p {
  color: #2E2A5C; font-weight: 700; }
:is(.st-key-preset_id, .st-key-open_choice) label[data-focus-visible] {
  outline: 2px solid #1F5FA6; outline-offset: 2px; }
/* a saved run's label: the automaton's name, then its generations and date in smaller type */
.st-key-open_choice label[data-testid=stRadioOption] p { font-size: 0.8rem; line-height: 1.35; }
.st-key-open_choice label[data-testid=stRadioOption] p::first-line { font-size: 1rem; }
.st-key-open_choice label[data-selected] p { font-weight: 400; }
.st-key-open_choice label[data-selected] p::first-line { font-weight: 700; }
.st-key-open_choice [role=radiogroup] { align-items: start; }
@media (prefers-reduced-motion: reduce) {
  :is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption]::before {
    transition: none; }
}
/* The eyepiece (World tab): a round lit field on the dark microscope body, the grid (the
   slide) inside it. Sizes come from the eyepiece's own box: --d is the field's diameter,
   --kw the slide's width as a share of it (set per grid), --bar the scale bar's share. */
.cl-scope { container: scope / size; height: clamp(18rem, calc(100vh - 31.5rem), 46rem);
  margin: -1.1rem -1.25rem 0.35rem; border-radius: 5px 5px 0 0; overflow: hidden; color: #EEEBF8;
  background: radial-gradient(ellipse 70% 80% at 50% 45%, #25233F 0%, #17162B 62%, #11101F 100%); }
.cl-view { --d: min(100cqw - 2.25rem, 100cqh - 2.25rem); position: relative; height: 100%; }
@container scope (max-aspect-ratio: 6/5) {
  .cl-view { --d: min(100cqw - 2.5rem, 100cqh - 6.5rem); }
}
.cl-scope .cl-stage-head { position: absolute; inset: 0.9rem 1.25rem auto; z-index: 2;
  margin: 0; pointer-events: none; }
.cl-scope .cl-name { color: #F4F2FB; }
.cl-scope .cl-gen, .cl-foot { color: #B4B0CF; }
.cl-field { position: absolute; left: 50%; top: 50%; width: var(--d); aspect-ratio: 1;
  translate: -50% -50%; border-radius: 50%; display: grid; place-items: center;
  background: radial-gradient(circle closest-side, #FFFEF8 0%, #FBF8EF 58%, #F1EBDA 84%,
    #DDD3BA 95%, #B8AC8E 100%);
  box-shadow: 0 0 0 1px rgba(255, 246, 220, 0.28), 0 0 3rem 0.4rem rgba(255, 236, 190, 0.14); }
/* graticule ring: fine ticks just outside the field, a longer one every 30 degrees */
.cl-field::before, .cl-field::after { content: ""; position: absolute; inset: -0.6rem;
  border-radius: 50%; pointer-events: none;
  -webkit-mask: radial-gradient(circle closest-side, transparent calc(100% - 0.55rem),
    #000 calc(100% - 0.5rem), #000 calc(100% - 0.1rem), transparent 100%);
  mask: radial-gradient(circle closest-side, transparent calc(100% - 0.55rem),
    #000 calc(100% - 0.5rem), #000 calc(100% - 0.1rem), transparent 100%); }
.cl-field::before { background: repeating-conic-gradient(rgba(238, 235, 248, 0.32) 0 0.35deg,
  transparent 0.35deg 5deg); }
.cl-field::after { inset: -0.9rem;
  background: repeating-conic-gradient(rgba(238, 235, 248, 0.5) 0 0.4deg,
  transparent 0.4deg 30deg); }
.cl-slide { width: calc(var(--d) * var(--kw)); aspect-ratio: var(--ar); line-height: 0;
  box-shadow: 0 0 0 1px rgba(46, 42, 92, 0.12), 0 0.15rem 0.6rem rgba(60, 48, 20, 0.16); }
.cl-scope img.cl-grid { width: 100%; height: auto; max-width: none; max-height: none;
  min-height: 0; margin: 0; image-rendering: auto; }
.cl-foot { position: absolute; inset: auto 1.25rem 0.8rem; z-index: 2; display: flex;
  justify-content: space-between; align-items: flex-end; gap: 1rem; font-size: 0.875rem;
  font-variant-numeric: tabular-nums; pointer-events: none; }
.cl-scale { display: inline-flex; flex-direction: column; gap: 0.3rem; }
.cl-bar { display: block; width: calc(var(--d) * var(--kw) * var(--bar)); min-width: 2px;
  height: 0.5rem; border: 2px solid #EEEBF8; border-top: none; }
/* The microscope's base under the eyepiece: playback in one row. Round knobs (icon only; the
   label stays the accessible name), the play knob lit like the field, the generation slider
   as a graduated focus track, the delay in a small popover. */
.st-key-scope_controls { width: calc(100% + 2.5rem) !important; max-width: none !important;
  margin: -1.35rem -1.25rem 0; padding: 0.55rem 1.25rem 0.6rem;
  flex-wrap: wrap; gap: 0.5rem 0.6rem; background: linear-gradient(#11101F, #1D1B34);
  box-shadow: inset 0 1px 0 rgba(238, 235, 248, 0.08); }
.st-key-scope_controls [data-testid="stButton"] button { width: 2.5rem; height: 2.5rem;
  min-height: 0; padding: 0; border-radius: 50%; color: #EEEBF8;
  border: 1px solid rgba(238, 235, 248, 0.3);
  background: radial-gradient(circle at 35% 30%, #3C3963, #24223F 62%, #1A1930);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14), 0 2px 3px rgba(0, 0, 0, 0.5); }
.st-key-scope_controls [data-testid="stButton"] button:hover:enabled { color: #FFFFFF;
  border-color: #EEEBF8; }
.st-key-scope_controls button:focus-visible { outline: 2px solid #9CC3F0; outline-offset: 2px; }
.st-key-scope_controls [data-testid="stButton"] button:disabled { opacity: 0.38; }
.st-key-scope_controls [data-testid="stButton"] [data-testid="stMarkdownContainer"] {
  position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
  white-space: nowrap; }
.st-key-scope_controls [data-testid="stButton"] [data-testid="stIconMaterial"] { margin: 0;
  font-size: 1.4rem; }
.st-key-play_pause button { width: 3rem !important; height: 3rem !important;
  color: #17162B !important;
  border-color: rgba(255, 246, 220, 0.7) !important;
  background: radial-gradient(circle at 40% 35%, #FFFEF8, #F4EEDD 62%, #D9CDAF) !important;
  box-shadow: 0 0 1rem rgba(255, 236, 190, 0.28), 0 2px 3px rgba(0, 0, 0, 0.5) !important; }
.st-key-play_pause button:hover { background: #FFFEF8 !important; }
.st-key-run_view,
.st-key-scope_controls [data-testid="stElementContainer"]:has([data-testid="stProgress"]) {
  flex: 1 1 10rem; min-width: 8rem; padding: 0 0.5rem 0.45rem;
  background: repeating-linear-gradient(90deg, rgba(238, 235, 248, 0.32) 0 1px,
    transparent 1px 0.625rem) center bottom / 100% 0.3rem no-repeat content-box; }
.st-key-scope_controls kbd, .st-key-run_view [data-testid="stSliderThumbValue"],
.st-key-run_view [data-testid="stSliderTickBar"] { display: none; }
/* the slider's track and thumb (no test ids: the track is the first child, the thumb the second) */
.st-key-run_view [role="group"] > div > div:first-child { background: rgba(238, 235, 248, 0.22);
  height: 0.25rem; }
.st-key-run_view [role="group"] > div > div:nth-child(2) { background: #FBF8EF;
  box-shadow: 0 0 0 2px #17162B, 0 0 0.7rem rgba(255, 236, 190, 0.55); }
.st-key-scope_controls [data-testid="stProgressBarTrack"] { height: 0.25rem;
  background: rgba(238, 235, 248, 0.22); }
.st-key-scope_controls [data-testid="stProgressBarTrack"] > div { background: #F1EBDA; }
.st-key-delay_menu button { height: 2.5rem; min-height: 0; border-radius: 1.25rem;
  color: #EEEBF8; background: transparent; border: 1px solid rgba(238, 235, 248, 0.3);
  font-variant-numeric: tabular-nums; }
.st-key-delay_menu button:hover:enabled { color: #FFFFFF; border-color: #EEEBF8; }
.st-key-delay_menu button:disabled { opacity: 0.45; color: #EEEBF8; background: transparent;
  border-color: rgba(238, 235, 248, 0.3); }
@media (max-width: 640px) {
  .st-key-run_view,
  .st-key-scope_controls [data-testid="stElementContainer"]:has([data-testid="stProgress"]) {
    order: -1; flex-basis: 100%; }
}
/* The population chart as a chart recorder's strip: paper with a major grid (one line per
   axis label, --nx x --ny divisions) and a minor one (5 per division), perforated edges, the
   ink as an image, and the pen: an arm across the paper and a nib on each trace. */
.cl-rec { display: grid; grid-template-columns: var(--yw) 1fr; column-gap: 0.5rem;
  margin-top: -0.35rem; padding-right: 0.9rem; color: #5C6178; font-size: 0.75rem;
  font-variant-numeric: tabular-nums; }
.cl-rec-title { grid-column: 2; margin-bottom: 0.3rem; font-size: 0.8rem; }
.cl-rec-y, .cl-rec-paper { padding: 0.55rem 0; }
.cl-rec-y > div { position: relative; height: 7rem; }
.cl-rec-y span { position: absolute; right: 0; translate: 0 50%; line-height: 1; }
.cl-rec-paper { position: relative; background-color: #FBF9F3;
  background-image: radial-gradient(circle, #FFFFFF 0.13rem, rgba(0, 0, 0, 0.06) 0.15rem,
    transparent 0.17rem), radial-gradient(circle, #FFFFFF 0.13rem, rgba(0, 0, 0, 0.06) 0.15rem,
    transparent 0.17rem);
  background-size: 1rem 0.55rem; background-position: 0.5rem 0, 0.5rem 100%;
  background-repeat: repeat-x; box-shadow: 0 0 0 1px #E4E0D4, 0 1px 3px rgba(46, 42, 92, 0.1); }
.cl-rec-plot { position: relative; height: 7rem; background-color: #FDFCF8;
  border-right: 1px solid #C3CEDF; border-bottom: 1px solid #C3CEDF;
  background-image:
    linear-gradient(90deg, #C3CEDF 1px, transparent 1px),
    linear-gradient(#C3CEDF 1px, transparent 1px),
    linear-gradient(90deg, #E8EDF4 1px, transparent 1px),
    linear-gradient(#E8EDF4 1px, transparent 1px);
  background-size: calc(100% / var(--nx)) 100%, 100% calc(100% / var(--ny)),
    calc(100% / var(--nx) / 5) 100%, 100% calc(100% / var(--ny) / 5); }
.cl-rec-plot img { position: absolute; inset: 0; width: 100%; height: 100%; max-width: none; }
.cl-rec-pen { position: absolute; top: -0.55rem; bottom: -0.55rem; width: 2px; translate: -1px 0;
  background: #5C6178; }
.cl-rec-pen::before { content: ""; position: absolute; top: -0.35rem; left: 50%;
  translate: -50% 0; border: 0.35rem solid transparent; border-top-color: #5C6178;
  border-bottom: none; }
.cl-rec-nib { position: absolute; width: 0.65rem; height: 0.65rem; translate: -50% -50%;
  border-radius: 50%; border: 2px solid #FFFFFF; box-shadow: 0 0 0 1px rgba(46, 42, 92, 0.4); }
.cl-rec-x { grid-column: 2; position: relative; height: 1.1rem; margin-top: 0.15rem; }
.cl-rec-x > span { position: absolute; top: 0; translate: -50% 0; }
@media (max-width: 640px) {
  .cl-rec-x > .cl-rec-odd { display: none; }
}
/* Messages as specimen tags: a coloured tab on the left with a punched hole and the kind's
   icon, the message on the tag. Colours come from the theme (config.toml); the tab repeats
   the kind's colour here because CSS cannot read the theme. */
[data-testid="stAlertContainer"] { position: relative; padding-left: 3.4rem !important;
  border-radius: 0 6px 6px 0;
  clip-path: polygon(0.75rem 0, 100% 0, 100% 100%, 0.75rem 100%, 0 calc(100% - 0.75rem),
    0 0.75rem); }
[data-testid="stAlertContainer"]::before { content: ""; position: absolute; inset: 0 auto 0 0;
  width: 2.4rem; background:
    radial-gradient(circle at 50% 1rem, #F3F5F8 0.24rem, rgba(0, 0, 0, 0.3) 0.25rem,
      rgba(255, 255, 255, 0.4) 0.3rem, rgba(255, 255, 255, 0.4) 0.4rem, transparent 0.42rem),
    var(--cl-tag, #6B7086); }
[data-testid="stAlertContainer"]::after { position: absolute; left: 0; top: 1.75rem; width: 2.4rem;
  text-align: center; color: #FFFFFF; font: 1.3rem/1 "Material Symbols Rounded";
  font-feature-settings: "liga"; content: var(--cl-tag-icon, "info"); }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { --cl-tag: #B3263A;
  --cl-tag-icon: "report"; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { --cl-tag: #A87410;
  --cl-tag-icon: "warning"; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { --cl-tag: #2E7A48;
  --cl-tag-icon: "check_circle"; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { --cl-tag: #1F5FA6;
  --cl-tag-icon: "info"; }
/* the spinner as a petri dish being scanned: agar in dish glass, an ink arc sweeping round */
[data-testid="stSpinnerIcon"] { width: 1.35rem !important; height: 1.35rem !important;
  border: 2px solid #C4CBD8 !important; border-radius: 50%;
  background: conic-gradient(rgba(46, 42, 92, 0.85) 0 18%, transparent 18% 100%),
    radial-gradient(circle, #F6E9C6 0 55%, #F0DFB4 56%); }
@media (prefers-reduced-motion: reduce) {
  [data-testid="stSpinnerIcon"] { animation: none !important; }
}
/* focusing: once, when a new automaton is placed on the stage */
.cl-focus .cl-field { animation: cl-lamp 0.7s ease-out both; }
.cl-focus .cl-slide { animation: cl-focus 1.2s cubic-bezier(0.2, 0.7, 0.2, 1) 0.15s both; }
@keyframes cl-lamp { from { filter: brightness(0.3); } }
@keyframes cl-focus { from { filter: blur(9px); transform: scale(1.04); } }
@media (prefers-reduced-motion: reduce) {
  .cl-focus .cl-field, .cl-focus .cl-slide { animation: none; }
}
/* Analysis tab: the notebook, the third instrument. A page of a bound lab notebook: squared
   paper, a cloth spine with stitching, a ruled margin with the entry numbers in it, a header
   filled in like a form, and prints of the slides taped in. What the experimenter wrote (the
   fields, numbers, questions, answers) is in a handwriting face; the printed form is not.
   Nothing sits on or left of the margin rule: the numbers hang between it and the text. */
.st-key-notebook { --cl-hand: "Patrick Hand", "Atkinson Hyperlegible Next", sans-serif;
  position: relative; margin-top: 1rem; padding: 1.25rem 1.5rem 1rem 6rem;
  background-color: #FDFCF8;
  background-image: linear-gradient(#E4EBF4 1px, transparent 1px),
    linear-gradient(90deg, #E4EBF4 1px, transparent 1px);
  background-size: 1.25rem 1.25rem; background-position: -1px -1px;
  border: 1px solid #D5DAE3; border-left: 1.1rem solid #2E2A5C; border-radius: 3px 6px 6px 3px;
  box-shadow: 0 1px 2px rgba(46, 42, 92, 0.08), 0 0.6rem 1.2rem -0.7rem rgba(46, 42, 92, 0.3); }
/* stitching on the spine, and the double margin rule */
.st-key-notebook::before { content: ""; position: absolute; top: 0.5rem; bottom: 0.5rem;
  left: -0.62rem; border-left: 2px dashed rgba(238, 235, 248, 0.45); }
.st-key-notebook::after { content: ""; position: absolute; top: 0; bottom: 0; left: 2.5rem;
  border-left: 4px double #D98080; }
.cl-page-head { display: grid; grid-template-columns: 1fr auto; gap: 0.5rem 1.5rem;
  align-items: baseline; padding-bottom: 0.7rem; border-bottom: 3px double #9AA3B8; }
.cl-page-head > :nth-child(even) { justify-self: end; }
.cl-page-field > span { font-size: 0.8rem; color: #5C6178; }
.cl-page-field b { font-family: var(--cl-hand); font-size: 1.2rem; font-weight: 400;
  display: inline-block; min-width: 4rem; padding: 0 0.2rem 0.05rem;
  border-bottom: 1px solid #9AA3B8; }
.cl-notebook-n { font-size: 0.875rem; color: #5C6178; font-variant-numeric: tabular-nums; }
[class*="st-key-entry_"] { position: relative; padding-top: 0.9rem;
  border-top: 1px solid rgba(92, 97, 120, 0.3); }
.st-key-notebook [class*="st-key-entry_"]:first-of-type { border-top: none; }
/* the entry number hangs left of the question, on the same baseline */
[class*="st-key-entry_"] .cl-step-n { display: inline-block; width: 3.25rem;
  margin-left: -3.25rem; padding-right: 0.75rem; box-sizing: border-box; text-align: right;
  font-family: var(--cl-hand); font-size: 1.6rem; line-height: 1; color: #5C6178; }
[class*="st-key-entry_"] strong { font-family: var(--cl-hand); font-size: 1.3rem;
  font-weight: 400; }
.cl-entry-lead { margin: 0.1rem 0 0; max-width: 34em; font-family: var(--cl-hand);
  font-size: 1.6rem; line-height: 1.25; text-wrap: pretty; }
[class*="st-key-entry_"] [data-testid="stMarkdown"] p:not(:has(.cl-step-n)) {
  font-family: var(--cl-hand); font-size: 1.15rem; }
/* a print of the slide, taped in slightly askew */
.cl-taped { position: relative; display: inline-block; margin: 0.8rem 0 0.4rem;
  padding: 0.4rem; background: #FFFFFF; rotate: -0.8deg;
  box-shadow: 0 1px 3px rgba(46, 42, 92, 0.2); }
[class*="st-key-entry_"]:nth-of-type(even) .cl-taped { rotate: 0.7deg; }
.cl-taped::before { content: ""; position: absolute; top: -0.6rem; left: 50%; width: 4.5rem;
  height: 1.15rem; translate: -50% 0; rotate: 2deg; background: rgba(246, 239, 207, 0.78);
  box-shadow: 0 0 0 1px rgba(190, 178, 130, 0.25); }
.cl-taped img.cl-grid { display: block; max-height: 13rem; min-height: 0; margin: 0;
  border: none; }
@media (max-width: 640px) {
  .st-key-notebook { padding-left: 3.9rem; border-left-width: 0.8rem; }
  .st-key-notebook::before { left: -0.47rem; }
  .st-key-notebook::after { left: 1.25rem; }
  [class*="st-key-entry_"] .cl-step-n { width: 2.25rem; margin-left: -2.25rem;
    padding-right: 0.5rem; }
  .cl-page-head { grid-template-columns: 1fr; }
  .cl-page-head > :nth-child(even) { justify-self: start; }
}
.cl-timeline { max-width: 35rem; margin: 0.6rem 0 0.25rem; }
.cl-timeline img { display: block; width: 100%; height: auto; }
.cl-timeline-labels { gap: 0.5rem; margin-top: 0.3rem; color: #5C6178; font-size: 0.875rem;
  font-variant-numeric: tabular-nums; }
.cl-legend .cl-swatch { margin-left: 0.6em; }
.cl-symbol { font-family: "Atkinson Hyperlegible Mono", monospace; color: #5C6178;
  margin-left: 0.35em; }
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def step_heading(number: int, title: str) -> None:
    """Heading of one step of the left column; the steps are a real sequence, so numbered."""
    first = " cl-first" if number == 1 else ""
    st.html(
        f'<h3 class="cl-step{first}"><span class="cl-step-n">{number}</span>'
        f"{html.escape(title)}</h3>"
    )


def swatch(color: str) -> str:
    return f'<span class="cl-swatch" style="background:{html.escape(color)}"></span>'


def state_lines(a: Automaton) -> str:
    lines = []
    for s in a.states:
        default = " (default)" if s.name == a.default_state else ""
        lines.append(
            f"{swatch(s.color)}{html.escape(s.name)}"
            f'<span class="cl-symbol">{html.escape(s.symbol)}</span>{default}'
        )
    return "<br>".join(lines)


def render_summary(a: Automaton) -> None:
    st.subheader(a.name, anchor=False)
    if a.description:
        st.write(a.description)
    st.html(
        '<dl class="cl-facts">'
        f"<dt>Grid</dt><dd>{html.escape(describe_grid(a))}</dd>"
        f"<dt>Neighbours</dt><dd>{html.escape(describe_neighborhood(a))}</dd>"
        f"<dt>States</dt><dd>{state_lines(a)}</dd>"
        "</dl>"
    )
    st.markdown("**Rules**, checked in order. A cell no rule applies to keeps its state.")
    st.markdown("\n".join(f"{i}. {describe_rule(r)}" for i, r in enumerate(a.rules, 1)))


def _issue_lines(issues) -> str:
    return "\n".join(f"- `{i.path}` {i.message}" if i.path else f"- {i.message}" for i in issues)


def render_issues(result: ValidationResult) -> None:
    if result.errors:
        st.error(_issue_lines(result.errors), title="This definition can't be used yet")
    if result.warnings:
        st.warning(_issue_lines(result.warnings), title="Worth checking")
