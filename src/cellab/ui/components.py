"""Reusable pieces of the Streamlit GUI: page styling, definition summary, validation messages."""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Collection, Sequence

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from cellab.model import ValidationResult
from cellab.ui.bench import bench_html

# Only what the theme in .streamlit/config.toml cannot do.
CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Patrick+Hand&display=swap");
[data-testid="stMainBlockContainer"] { padding-top: 4.25rem; }
/* segmented controls and chips wrap instead of scrolling sideways, which hid options on a
   phone (the Build form's Neighbours, the Analysis questions, the shelf's automata) */
[data-testid="stButtonGroup"] > div:last-child { flex-wrap: wrap; overflow: visible; }
/* the chosen one in a deeper blue: the accent is under 4.5:1 on its tint while hovered */
[data-testid="stButtonGroup"] button:is([aria-checked="true"], [aria-pressed="true"],
  [data-selected="true"]) { color: #18487F !important; }
/* a choice beside a number field or a select box is as tall as the field: labels level */
:is(.st-key-f_boundary, .st-key-f_neighborhood, .st-key-nn_horizon) [role=radiogroup] button {
  height: 2.5rem; }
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
/* a state's swatch, name and number stay together when the line wraps */
.cl-item { display: inline-block; max-width: 100%; }
.cl-counts .cl-item { margin-left: 0.35em; margin-right: 0.3em; }
.cl-counts b { color: #2E2A5C; font-weight: 700; margin-left: 0.25em; }
.cl-step-n { font-weight: 400; color: #5C6178; min-width: 1ch; }
/* the Lab's step numbers in a circle like the protocol's letters; filled once the step is ready */
.cl-step { align-items: center; }
.cl-step .cl-step-n { display: inline-grid; place-items: center; flex: none; width: 1.9rem;
  height: 1.9rem; border: 1.5px solid #2E2A5C; border-radius: 50%; color: #2E2A5C;
  font-size: 1rem; font-weight: 700; font-variant-numeric: tabular-nums;
  transition: background-color 0.25s, color 0.25s; }
.cl-step.cl-ready .cl-step-n { background: #2E2A5C; color: #FFFFFF; }
.cl-page { font-size: 1.5rem; margin-bottom: 0.75rem; }
.cl-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
  white-space: nowrap; }
/* the Lab's main heading is only for screen readers: it takes no room in the layout */
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] > h1.cl-sr) { position: absolute;
  width: 1px; }  /* at full width it reached past the page and made it scroll sideways */
/* captions in muted ink: Streamlit's 60% ink is under 4.5:1 on the page */
[data-testid="stCaptionContainer"] { color: #5C6178 !important; opacity: 1 !important; }
/* The header as the front edge of the bench: a hairline and a lip of shade under it. The page
   links in muted ink; the current page in ink, bold, underlined by a 3px accent bar (the
   result tabs' language: the open tab has a 3px accent edge too). */
[data-testid="stHeader"] { background: #F3F5F8;
  box-shadow: 0 1px 0 #D5DAE3, 0 3px 4px -2px rgba(46, 42, 92, 0.12); }
[data-testid="stTopNavLink"] { position: relative; overflow: visible; padding: 0 0.6rem;
  background: transparent !important; color: #5C6178; }
[data-testid="stTopNavLink"] [data-testid="stMarkdownContainer"] p { font-size: 1rem; }
[data-testid="stTopNavLink"]:hover { color: #2E2A5C; }
[data-testid="stTopNavLink"]::after { content: ""; position: absolute; left: 0.35rem;
  right: 0.35rem; bottom: 0; height: 3px; border-radius: 3px 3px 0 0;
  background: transparent; }
[data-testid="stTopNavLink"]:hover::after { background: #C9CFDA; }
[data-testid="stTopNavLink"][aria-current="page"] { color: #2E2A5C; }
[data-testid="stTopNavLink"][aria-current="page"] p { font-weight: 700; }
[data-testid="stTopNavLink"][aria-current="page"]::after { background: #1F5FA6; }
[data-testid="stTopNavLink"]:focus-visible { outline: 2px solid #1F5FA6; outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) {
  .cl-step .cl-step-n { transition: none; }
}
.cl-swatch {
  display: inline-block; width: 0.95em; height: 0.95em; margin-right: 0.45em;
  border: 1px solid #7A8094; border-radius: 2px; vertical-align: -0.12em;
}
/* Build: the form as a protocol sheet on a clipboard. Lettered sections (the sheet sits in
   step 1 of the page), fields written on lines; tables and choices keep their own look. */
.st-key-clipboard { position: relative; margin-top: 0.75rem; padding: 1.7rem 0.55rem 0.8rem;
  border-radius: 0.65rem; background-color: #A3825C;
  background-image: repeating-linear-gradient(97deg, rgba(255, 255, 255, 0.035) 0 2px,
    rgba(0, 0, 0, 0.035) 2px 5px), linear-gradient(160deg, #B5936A, #9C7B55 60%, #8E6F4B);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25), inset 0 -1px 0 rgba(0, 0, 0, 0.2),
    0 1px 2px rgba(46, 42, 92, 0.2), 0 0.8rem 1.4rem -0.8rem rgba(46, 42, 92, 0.5); }
/* the clip: a steel plate riveted to the board, gripping the top of the paper, and its lever */
.st-key-clipboard::before { content: ""; position: absolute; z-index: 2; top: 0.45rem; left: 50%;
  translate: -50% 0; width: 9rem; height: 2.4rem; border-radius: 0.5rem 0.5rem 0.3rem 0.3rem;
  background: radial-gradient(circle at 22% 38%, #7D8496 0.16rem, transparent 0.2rem),
    radial-gradient(circle at 78% 38%, #7D8496 0.16rem, transparent 0.2rem),
    linear-gradient(#EEF0F4, #B4BAC7 45%, #9299A9 55%, #C9CED8);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8), 0 2px 3px rgba(0, 0, 0, 0.35); }
.st-key-clipboard::after { content: ""; position: absolute; z-index: 3; top: 0.15rem; left: 50%;
  translate: -50% 0; width: 5.5rem; height: 0.85rem; border-radius: 0.45rem;
  background: linear-gradient(#D7DBE3, #8D94A6);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7), 0 1px 2px rgba(0, 0, 0, 0.4); }
.st-key-protocol { position: relative; padding: 2.1rem 0.95rem 1.4rem; background: #FFFEFB;
  border-radius: 2px; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25), 0 0 0 1px rgba(0, 0, 0, 0.06); }
@media (max-width: 640px) {
  .st-key-clipboard { padding-left: 0.5rem; padding-right: 0.5rem; }
}
.cl-proto-head { display: flex; flex-wrap: wrap; justify-content: space-between;
  align-items: baseline; gap: 0.25rem 1rem; padding-bottom: 0.45rem;
  border-bottom: 2px solid #2E2A5C; }
.cl-proto-head > :first-child { font-weight: 700; font-size: 1.15rem; }
.cl-proto-head > :last-child { color: #5C6178; font-size: 0.8rem; }
.cl-proto-step { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.2rem 0.6rem;
  margin-top: 0.4rem; padding-top: 0.8rem; border-top: 1px dashed #C9CFDA; font-weight: 700; }
.cl-proto-n { display: inline-grid; place-items: center; flex: none; width: 1.6rem;
  height: 1.6rem; border: 1.5px solid #2E2A5C; border-radius: 50%; font-size: 0.85rem;
  translate: 0 -0.1rem; }
.cl-proto-hint { flex-basis: 100%; padding-left: 2.2rem; font-weight: 400; color: #5C6178;
  font-size: 0.875rem; }
.st-key-protocol :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
  [data-testid="stNumberInputContainer"], .react-aria-ComboBox > [role="group"]) {
  background: transparent !important; border-width: 0 0 1.5px !important;
  border-color: #7A8094 !important; border-radius: 0 !important; }
.st-key-protocol :is(input, textarea) { background: transparent !important; }
.st-key-protocol :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
  [data-testid="stNumberInputContainer"], .react-aria-ComboBox > [role="group"]):focus-within {
  border-color: #1F5FA6 !important; border-bottom-width: 2px !important;
  background: rgba(31, 95, 166, 0.04) !important; }
/* Describe: a lab order slip. The user writes on the ruled sheet; under the perforation (with the
   notches of a tear-off form) is the lab's copy, tinted like carbon paper: how it was read. */
.st-key-slip { margin-top: 0.75rem; padding: 1rem 1.1rem 1.1rem; background: #FFFEFB;
  border-radius: 2px;
  box-shadow: 0 1px 2px rgba(46, 42, 92, 0.25), 0 0 0 1px rgba(46, 42, 92, 0.08),
    0 0.8rem 1.4rem -1rem rgba(46, 42, 92, 0.45); }
textarea[aria-label="Describe the automaton in English"] { padding: 0 0.75rem; font-size: 1rem;
  line-height: 1.8rem;
  background: #FFFEFB repeating-linear-gradient(transparent 0 calc(1.8rem - 1px),
    #D5DFEC calc(1.8rem - 1px) 1.8rem) local; }
.st-key-slip [data-testid="stTextAreaRootElement"]:not(:focus-within) {
  border-color: #7A8094 !important; }
/* the character counter sits under the ruled sheet, not on its last line; the room is always
   there, so nothing moves when the counter appears */
.st-key-slip [data-testid="stTextAreaRootElement"] { margin-bottom: 1.4rem; }
.cl-slip-hint { margin: 0; color: #5C6178; font-size: 0.9rem; }
.st-key-slip_copy { position: relative; margin: 0.4rem -1.1rem -1.1rem; padding: 1.2rem 1.1rem;
  width: calc(100% + 2.2rem) !important; max-width: none;
  background: #EDF2F9; border-top: 2px dashed #9AA6BC;
  border-radius: 0 0 2px 2px; }
.st-key-slip_copy::before, .st-key-slip_copy::after { content: ""; position: absolute;
  top: calc(-0.45rem - 1px); width: 0.45rem; height: 0.9rem; background: #F3F5F8; }
.st-key-slip_copy::before { left: -1px; border-radius: 0 0.45rem 0.45rem 0; }
.st-key-slip_copy::after { right: -1px; border-radius: 0.45rem 0 0 0.45rem; }
/* The text as the lab marked it: a tint and an underline style per kind, never colour alone. */
/* Answers can be as long as a condition: they wrap, because their ends tell them apart. */
[class*="st-key-answer_"] button { height: auto; min-height: 2.5rem; }
[class*="st-key-answer_"] button :is(div, span, p) { white-space: normal; overflow: visible;
  text-align: left; }
.cl-slip-marked p { margin: 0; max-height: 15rem; overflow-y: auto; white-space: pre-wrap;
  overflow-wrap: anywhere; line-height: 1.75; font-size: 1rem; }
.cl-slip-marked p:focus-visible { outline: 2px solid #1F5FA6; outline-offset: 3px; }
.cl-slip-marked mark { padding: 0.05em 0.1em; color: inherit; border-radius: 1px;
  -webkit-box-decoration-break: clone; box-decoration-break: clone;
  text-decoration: underline 2px; text-underline-offset: 0.25em; text-decoration-skip-ink: none; }
.cl-slip-marked .cl-mark-fix { background: #FBDDE1; text-decoration: underline wavy #B3263A 1.5px; }
.cl-slip-marked .cl-mark-known { background: #FFFFFF; text-decoration: underline double #2E2A5C; }
.cl-slip-marked .cl-mark-states { background: #F8DEE8; text-decoration-color: #B23A63; }
.cl-slip-marked .cl-mark-world { background: #D9EBDD;
  text-decoration: underline dotted #3F7F55 2px; }
.cl-slip-marked .cl-mark-rule { background: #DAD8EF; text-decoration: underline #6A63AE 1px; }
.cl-slip-marked .cl-mark-when { background: #F9E5BE;
  text-decoration: underline dashed #96660C 1.5px; }
.cl-slip-marked .cl-mark-chance { background: #F6D8C8; text-decoration: underline double #A1481A; }
.cl-slip-marked .cl-mark-start { background: #CDE9EC; text-decoration: underline #0F7285 3px; }
.cl-slip-marked ul { display: flex; flex-wrap: wrap; gap: 0.2rem 0.9rem; margin: 0.7rem 0 0;
  padding: 0; list-style: none; }
.cl-slip-marked li { margin: 0; padding: 0; font-size: 0.875rem; }
.cl-slip-marked li:last-child { color: #5C6178; }
:is(.cl-slip-marked, .cl-slip-reading) h3 { margin: 0 0 0.6rem; padding: 0;
  font-size: 1.05rem; font-weight: 700; }
.cl-slip-reading dl { display: grid; grid-template-columns: max-content 1fr; gap: 0.5rem 1rem;
  margin: 0; padding: 0; }
.cl-slip-reading dt { margin: 0; padding: 0; color: #5C6178; font-weight: 400; }
.cl-slip-reading dd { margin: 0; padding: 0; min-width: 0; overflow-wrap: anywhere; }
.cl-slip-reading :is(ul, ol) { margin: 0; padding-left: 1.2rem; }
.cl-slip-reading li { margin: 0 0 0.25rem; padding: 0; font-size: 1rem; }
.cl-slip-reading .cl-slip-states { display: flex; flex-wrap: wrap; gap: 0.1rem 1rem; padding: 0;
  list-style: none; }
.cl-slip-filled { margin-top: 0.9rem; padding-top: 0.8rem; border-top: 1px solid #C9D3E2; }
.cl-slip-filled h3 { margin-bottom: 0.3rem; }
/* Saved runs: the automaton chips are typed paper labels, like those on a lab shelf; the
   button that deletes a run from the disk is the error colour, not the accent. */
.st-key-shelf_kinds button { border-radius: 2px; background: #FFFEFB; border-color: #CFC9B8;
  font-family: "Atkinson Hyperlegible Mono", monospace; font-size: 0.85rem;
  box-shadow: 0 1px 1px rgba(46, 42, 92, 0.12); }
.st-key-shelf_kinds button[data-testid="stBaseButton-pillsActive"] { background: #EAF1FA;
  border-color: #1F5FA6; color: #18487F; }
.st-key-discard_run button { background: #B3263A; border-color: #B3263A; color: #FFFFFF; }
.st-key-discard_run button:hover { background: #93202F; border-color: #93202F; color: #FFFFFF; }
/* JSON tab: the definition as a printout on continuous paper: sprocket holes down both
   margins behind perforations, a green bar every three lines (the code's lines are 1.4rem),
   one ink with the keys in bold. The code block keeps its copy button. */
.st-key-printout { position: relative; gap: 0.5rem; padding: 0.9rem 2.5rem 1.2rem;
  background-color: #FFFEFB; background-repeat: repeat-y; background-size: 100% 1.5rem;
  background-image:
    radial-gradient(circle at 1.2rem 0.75rem, #F3F5F8 0.3rem, rgba(46, 42, 92, 0.3) 0.32rem,
      transparent 0.36rem),
    radial-gradient(circle at calc(100% - 1.2rem) 0.75rem, #F3F5F8 0.3rem,
      rgba(46, 42, 92, 0.3) 0.32rem, transparent 0.36rem);
  box-shadow: 0 1px 2px rgba(46, 42, 92, 0.12), 0 0.5rem 1rem -0.6rem rgba(46, 42, 92, 0.3); }
.st-key-printout::before, .st-key-printout::after { content: ""; position: absolute; top: 0;
  bottom: 0; border-left: 1px dashed #C9CFDA; }
.st-key-printout::before { left: 2.3rem; }
.st-key-printout::after { right: 2.3rem; }
.cl-print-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 1rem;
  padding: 0 0.6rem 0.4rem; border-bottom: 1px dashed #9AA3B8; color: #5C6178;
  font: 0.8rem "Atkinson Hyperlegible Mono", monospace; }
.st-key-printout [data-testid="stCode"] pre { padding: 0 0.6rem !important; border-radius: 0;
  background: repeating-linear-gradient(#E3EEE2 0 4.2rem, transparent 4.2rem 8.4rem) !important; }
.st-key-printout [data-testid="stCode"] :is(code, code span, .token) { color: #2E2A5C !important; }
.st-key-printout [data-testid="stCode"] .token.property { font-weight: 700; }
@media (max-width: 640px) {
  .st-key-printout { padding-left: 1.9rem; padding-right: 1.9rem; }
  .st-key-printout::before { left: 1.7rem; }
  .st-key-printout::after { right: 1.7rem; }
}
/* Empty states: the empty object on the bench, then what to do. */
.cl-bench { display: flex; flex-direction: column; align-items: center; gap: 0.6rem;
  padding: 1.75rem 1.25rem 1.5rem; border: 1px dashed #C9CFDA; border-radius: 6px;
  background: rgba(255, 255, 255, 0.55); text-align: center; color: #5C6178; }
.cl-bench img { width: 10rem; max-width: 60%; height: auto; }
.cl-bench p { max-width: 32rem; margin: 0; text-wrap: pretty; }
.cl-bench code { font-size: 0.85em; overflow-wrap: anywhere; }
/* Result tabs as index dividers, each in the material of what it holds: the microscope body
   (World), notebook paper (Analysis), slide glass (Definition), green-bar paper (JSON). The
   open one stands taller and bold; its icon comes from the Material Symbols font. */
[data-testid="stTabs"] [role="tablist"] { gap: 0.3rem; align-items: flex-end;
  border-bottom: 1px solid #C9CFDA; }
[data-testid="stTabs"] .react-aria-SelectionIndicator { display: none; }
[data-testid="stTab"] { --tab-bg: #FFFEFB; --tab-ink: #2E2A5C; position: relative;
  display: flex; align-items: center; gap: 0.4rem; margin-bottom: -1px;
  --tab-margin: 0.55rem;
  padding: 0.35rem 0.85rem 0.3rem; border: 1px solid rgba(46, 42, 92, 0.2); border-bottom: none;
  border-radius: 7px 7px 0 0; background: var(--tab-bg); color: var(--tab-ink);
  opacity: 0.72; }
[data-testid="stTab"]:hover { opacity: 0.9; }
[data-testid="stTab"] p { color: var(--tab-ink); }
[data-testid="stTab"]::before { color: var(--tab-ink); font: 1.05rem/1 "Material Symbols Rounded";
  font-feature-settings: "liga"; content: var(--tab-icon); content: var(--tab-icon) / "";
  opacity: 0.8; }  /* / "": a screen reader does not read the icon's name */
[data-testid="stTab"][aria-selected="true"] { opacity: 1; padding-top: 0.6rem;
  padding-bottom: 0.45rem; border-top: 3px solid #1F5FA6;
  box-shadow: 0 -2px 5px rgba(46, 42, 92, 0.12); }
[data-testid="stTab"][aria-selected="true"] p { font-weight: 700; }
[data-testid="stTab"][aria-selected="true"]::before { opacity: 1; }
[data-testid="stTab"]:focus-visible { outline: 2px solid #1F5FA6; outline-offset: 2px; }
[data-testid="stTab"][data-key="0"] { --tab-bg: #24223D; --tab-ink: #EEEBF8;
  --tab-icon: "biotech"; }
[data-testid="stTab"][data-key="1"] { --tab-icon: "edit_note";
  background: linear-gradient(90deg, transparent var(--tab-margin),
    #D98080 var(--tab-margin) calc(var(--tab-margin) + 0.1rem),
    transparent calc(var(--tab-margin) + 0.1rem)), #FDFCF8; }
[data-testid="stTab"][data-key="2"] { --tab-icon: "label";
  background: linear-gradient(120deg, #DCE6EE, #F2F6F9 45%, #E3EBF1); }
[data-testid="stTab"][data-key="3"] { --tab-icon: "receipt_long";
  background: repeating-linear-gradient(#E3EEE2 0 0.45rem, #FFFEFB 0.45rem 0.9rem); }
/* four tabs fit a narrow column (a phone, a tablet, the result side while building) without
   their icons: none is hidden behind a scroll arrow */
[data-testid="stTabs"] { container: tabs / inline-size; }
@container tabs (max-width: 26.5rem) {
  [data-testid="stTabs"] [role="tablist"] { gap: 0.2rem; }
  [data-testid="stTab"] { --tab-margin: 0.25rem; padding-left: 0.55rem; padding-right: 0.55rem; }
  [data-testid="stTab"]::before { display: none; }
}
@container tabs (max-width: 18rem) {
  [data-testid="stTabs"] [role="tablist"] { gap: 0.1rem; }
  [data-testid="stTab"] { --tab-margin: 0.1rem; padding-left: 0.3rem; padding-right: 0.3rem; }
}
/* Definition tab: the specimen. A glass slide (75 x 25 mm, so 3:1) with the name written on
   its frosted end and the culture under a cover slip, then the catalogue card filed with it:
   typed, a red header rule, faint blue ruling under the rules. */
.cl-specimen { --type: "Atkinson Hyperlegible Mono", monospace; margin-top: 0.25rem;
  container: specimen / inline-size; }
.cl-glass { position: relative; display: grid; grid-template-columns: minmax(8.5rem, 34%) 1fr;
  aspect-ratio: 3 / 1; overflow: clip; border-radius: 5px; border: 1px solid #B9C3D2;
  background: linear-gradient(120deg, #DCE6EE, #F2F6F9 38%, #E3EBF1 62%, #D3DEE8);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), inset 0 -1px 0 rgba(46, 42, 92, 0.08),
    0 0.15rem 0.5rem rgba(46, 42, 92, 0.16); }
.cl-glass::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(105deg, transparent 52%, rgba(255, 255, 255, 0.55) 58%,
    transparent 66%); }
.cl-frost { display: flex; flex-direction: column; justify-content: center; gap: 0.2rem;
  min-width: 0; padding: 0.75rem 1rem; border-right: 1px solid #C7D0DC; background-color: #F3F4F1;
  background-image: radial-gradient(rgba(46, 42, 92, 0.07) 0.6px, transparent 0.8px),
    radial-gradient(rgba(255, 255, 255, 0.9) 0.6px, transparent 0.8px);
  background-size: 3px 3px, 4px 4px; background-position: 0 0, 1px 2px; }
.cl-label-name { font-family: "Patrick Hand", "Atkinson Hyperlegible Next", sans-serif;
  font-size: clamp(1.2rem, 4cqi, 2rem); line-height: 1.05; color: #2E2A5C;
  overflow-wrap: anywhere; }
.cl-label-sub { font-family: "Patrick Hand", "Atkinson Hyperlegible Next", sans-serif;
  font-size: 1.05rem; color: #5C6178; }
.cl-coverslip { position: relative; z-index: 1; align-self: center; justify-self: center;
  height: 78%; aspect-ratio: 1;
  padding: 3%; border: 1px solid rgba(150, 165, 188, 0.7); background: rgba(255, 255, 255, 0.35);
  box-shadow: 0 0 0 0.3rem rgba(255, 255, 255, 0.2); }
.cl-coverslip img { display: block; width: 100%; height: 100%; image-rendering: pixelated;
  opacity: 0.92; }
.cl-card { margin-top: 1.1rem; padding: 0.9rem 1.25rem 1rem; background: #FFFEFB;
  border: 1px solid #E2DED2; border-radius: 3px; font-family: var(--type); font-size: 0.9rem;
  box-shadow: 0 1px 2px rgba(46, 42, 92, 0.1), 0 0.5rem 1rem -0.6rem rgba(46, 42, 92, 0.25); }
.cl-card-head { display: flex; justify-content: space-between; gap: 1rem; align-items: baseline;
  padding-bottom: 0.35rem; margin-bottom: 0.6rem; border-bottom: 2px solid #D98080;
  font-weight: 700; font-size: 1.05rem; }
.cl-card-file { font-weight: 400; font-size: 0.75rem; color: #5C6178; }
.cl-card-desc { margin: 0 0 0.6rem; color: #5C6178; }
.cl-card-facts { display: grid; grid-template-columns: max-content 1fr; gap: 0.55rem 1.25rem;
  margin: 0 0 0.9rem !important; padding: 0 !important; align-items: center; }
.cl-card-facts dt, .cl-card-facts dd { margin: 0 !important; padding: 0 !important; }
.cl-card-facts dt { color: #5C6178; }
.cl-card-nb { display: flex; align-items: center; gap: 0.75rem; }
.cl-nb { flex: none; width: auto; height: auto; max-width: 4.5rem; max-height: 4.5rem; }
.cl-chips { display: flex; flex-wrap: wrap; gap: 0.4rem 1.1rem; }
.cl-chip { display: inline-flex; align-items: center; gap: 0.45rem; }
.cl-chip-stain { display: inline-grid; place-items: center; width: 1.5rem; height: 1.5rem;
  border-radius: 3px; box-shadow: inset 0 0 0 1px rgba(46, 42, 92, 0.35);
  font-weight: 700; font-size: 0.85rem; }
.cl-chip-note { color: #5C6178; }
.cl-card-rules-head { margin: 0 0 0.2rem; color: #5C6178; }
.cl-card-rules { margin: 0 !important; padding-left: 2.2rem !important; line-height: 1.75rem;
  background: repeating-linear-gradient(transparent 0 calc(1.75rem - 1px), #DCE5F0
    calc(1.75rem - 1px) 1.75rem); }
.cl-card-rules li { margin: 0 !important; padding: 0 !important; }
/* a narrow column (the result side while building): a less extreme slide, so the label fits */
@container specimen (max-width: 34rem) {
  .cl-glass { aspect-ratio: 2.3 / 1; grid-template-columns: minmax(8rem, 38%) 1fr; }
  .cl-frost { padding: 0.6rem 0.75rem; }
}
@media (max-width: 640px) {
  .cl-glass { grid-template-columns: 1fr; aspect-ratio: auto; }
  .cl-frost { border-right: none; border-bottom: 1px solid #C7D0DC; }
  .cl-coverslip { height: auto; width: 55%; margin: 0.8rem 0; }
  .cl-card-facts { grid-template-columns: 1fr; gap: 0.15rem; }
  .cl-card-facts dd { margin-bottom: 0.45rem !important; }
}
textarea[aria-label="Definition (JSON)"] {
  font-family: "Atkinson Hyperlegible Mono", monospace; font-size: 0.85rem; }
/* the grid fits the window, so the playback controls under it stay in view */
img.cl-grid { display: block; margin: 0.4rem auto; width: auto; height: auto; max-width: 100%;
  max-height: calc(100vh - 29rem); min-height: 12rem; object-fit: contain;
  image-rendering: pixelated; }
.cl-legend { color: #5C6178; font-size: 0.875rem; }
/* Known automata (Lab) and saved runs (Saved runs shelf) as petri dishes seen from above:
   each radio option is a dish (glass rim, amber agar, a culture grown in it) with its name
   under it. The radio's circle is hidden; the selected dish gets an accent ring. Cultures:
   definition_panel.dish_css and run_panel._shelf_dish_css. */
:is(.st-key-preset_id, .st-key-open_choice) { width: 100% !important; }
:is(.st-key-preset_id, .st-key-open_choice) [role=radiogroup] { display: grid; width: 100%;
  grid-template-columns: repeat(auto-fill, minmax(6.75rem, 1fr)); gap: 0.6rem 0.4rem;
  align-items: start; }  /* dishes level, also beside a name on two lines */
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
.st-key-open_choice label[data-testid=stRadioOption] p strong { font-size: 1rem;
  font-weight: 400; }
.st-key-open_choice label[data-selected] p { font-weight: 400; }
.st-key-open_choice label[data-selected] p strong { font-weight: 700; }
.st-key-open_choice label[data-testid=stRadioOption] p { overflow-wrap: anywhere; }
.st-key-shelf_kinds button { max-width: 100%; height: auto; }
.st-key-shelf_kinds button p { white-space: normal; overflow-wrap: anywhere; }
@media (prefers-reduced-motion: reduce) {
  :is(.st-key-preset_id, .st-key-open_choice) label[data-testid=stRadioOption]::before {
    transition: none; }
}
/* The eyepiece (World tab): a round lit field on the dark microscope body, the grid (the
   slide) inside it. Sizes come from the eyepiece's own box: --d is the field's diameter,
   --kw the slide's width as a share of it (set per grid), --bar the scale bar's share. */
.cl-scope { container: scope / size; height: clamp(18rem, calc(100vh - 34.25rem), 46rem);
  margin: -1.1rem -1.25rem 0.35rem; border-radius: 5px 5px 0 0; overflow: hidden; color: #EEEBF8;
  background: radial-gradient(ellipse 70% 80% at 50% 45%, #25233F 0%, #17162B 62%, #11101F 100%); }
.cl-view { --d: min(100cqw - 2.25rem, 100cqh - 2.25rem); position: relative; height: 100%; }
.cl-scope .cl-stage-head { position: absolute; inset: 0.9rem 1.25rem auto; z-index: 2;
  margin: 0; pointer-events: none; }
/* the corners beside the field: two lines at most, up to where the field's top begins */
.cl-scope .cl-stage-head > span { max-width: calc(50cqw - 10.5rem); line-height: 1.3; }
.cl-scope .cl-name { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2;
  overflow: hidden; overflow-wrap: anywhere; }
.cl-scope .cl-gen { text-align: right; text-wrap: balance; }
/* no room beside the field: a strip of its own above it, one line, the name cut first */
@container scope (max-width: 40rem) {
  .cl-view { --d: min(100cqw - 2.5rem, 100cqh - 4.6rem); }
  .cl-field { top: calc(3rem + (100cqh - 5.6rem) / 2); }
  .cl-scope .cl-stage-head { inset: 0 0 auto; height: 2.4rem; padding: 0 1.25rem;
    align-items: center; border-bottom: 1px solid rgba(238, 235, 248, 0.14); }
  .cl-scope .cl-stage-head > span { max-width: none; white-space: nowrap; }
  .cl-scope .cl-name { display: block; min-width: 0; text-overflow: ellipsis; font-size: 1rem; }
  .cl-scope .cl-gen { flex: none; font-size: 0.9rem; }
}
/* nearly square (a phone): the scale and size need the room under the field too */
@container scope (max-aspect-ratio: 6/5) {
  .cl-view { --d: min(100cqw - 2.5rem, 100cqh - 6.5rem); }
}
/* the strip takes its height from the body, not from the field */
@media (max-width: 1250px) { .cl-scope { height: clamp(20.4rem, calc(100vh - 34.25rem), 46rem); } }
@media (max-width: 640px) { .cl-scope { height: clamp(22.5rem, calc(100vh - 34.25rem), 46rem); } }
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
.st-key-run_view [role="group"] > div > div:first-child { background: rgba(238, 235, 248, 0.42);
  height: 0.25rem; }
.st-key-run_view [role="group"] > div > div:nth-child(2) { background: #FBF8EF;
  box-shadow: 0 0 0 2px #17162B, 0 0 0.7rem rgba(255, 236, 190, 0.55); }
.st-key-run_view [role="group"] > div > div:nth-child(2):has(input:focus-visible) {
  outline: 2px solid #9CC3F0; outline-offset: 4px; }
.st-key-run_bar:focus { outline: none; }  /* focused by code only, to read on from there */
.st-key-scope_controls [data-testid="stProgressBarTrack"] { height: 0.25rem;
  background: rgba(238, 235, 248, 0.42); }
.st-key-scope_controls [data-testid="stProgressBarTrack"] > div { background: #F1EBDA; }
.st-key-delay_menu button { height: 2.5rem; min-height: 0; border-radius: 1.25rem;
  color: #EEEBF8; background: transparent; border: 1px solid rgba(238, 235, 248, 0.3);
  font-variant-numeric: tabular-nums; }
.st-key-delay_menu button:hover:enabled { color: #FFFFFF; border-color: #EEEBF8; }
.st-key-delay_menu button:disabled { opacity: 0.45; color: #EEEBF8; background: transparent;
  border-color: rgba(238, 235, 248, 0.3); }
/* too narrow for one row (a phone, a tablet's column): the track on its own line */
.st-key-stage { container: stage / inline-size; }
@container stage (max-width: 32rem) {
  .st-key-run_view,
  .st-key-scope_controls [data-testid="stElementContainer"]:has([data-testid="stProgress"]) {
    order: -1; flex-basis: 100%; }
}
/* Initial world as inoculating the slide: each share labelled with its stain (the colour comes
   from a per-state rule in run_panel._share_label_css), the mix as a strip of stain, the text
   world typed on squared paper (one square per character), the symbols as stain chips. */
.st-key-inoculum { flex-wrap: wrap; row-gap: 0.75rem; }
.st-key-inoculum [class*="st-key-w_p_"] [data-testid="stWidgetLabel"] p::before {
  content: ""; display: inline-block; width: 0.95em; height: 0.95em; margin-right: 0.45em;
  border: 1px solid #7A8094; border-radius: 2px; vertical-align: -0.12em; }
/* the four sources and the four kinds of world would wrap 3 + 1 in a narrow column, leaving the
   last one alone: tighter first (the sources), then 2 x 2 */
[data-testid="stColumn"]:has(.st-key-source) { container: setup / inline-size; }
@container setup (max-width: 24rem) {
  .st-key-source [role=radiogroup] > button { padding-left: 0.5rem; padding-right: 0.5rem; }
}
@container setup (max-width: 20.5rem) {
  .st-key-source [role=radiogroup] { display: grid; grid-template-columns: 1fr 1fr; }
  .st-key-source button { width: 100%; margin: 0; }
  .st-key-source button:nth-child(even) { width: calc(100% + 1px); margin-left: -1px; }
  .st-key-source button:nth-child(2) { border-top-right-radius: 0.5rem; }
  .st-key-source button:nth-child(3) { border-bottom-left-radius: 0.5rem; }
  .st-key-source button:nth-child(3):not([aria-checked="true"]) {
    border-left: 1px solid #D5DAE3 !important; }
}
@container setup (max-width: 26rem) {
  .st-key-w_kind [role=radiogroup] { display: grid; grid-template-columns: 1fr 1fr; }
  .st-key-w_kind button { width: 100%; margin: 0; }
  .st-key-w_kind button:nth-child(even) { width: calc(100% + 1px); margin-left: -1px; }
  .st-key-w_kind button:nth-child(2) { border-top-right-radius: 0.5rem; }
  .st-key-w_kind button:nth-child(3) { border-bottom-left-radius: 0.5rem; }
  .st-key-w_kind button:nth-child(3):not([aria-checked="true"]) {
    border-left: 1px solid #D5DAE3 !important; }
}
.cl-mix { margin-top: 0.15rem; }
.cl-mix-strip { display: flex; height: 0.6rem; margin-bottom: 0.4rem; overflow: hidden;
  border: 1px solid #7A8094; border-radius: 2px; }
.cl-world-note { margin: 0; color: #5C6178; font-size: 0.9rem; font-variant-numeric: tabular-nums; }
.cl-world-note .cl-item { margin-right: 0.25em; }
.cl-world-note b { color: #2E2A5C; font-weight: 700; }
.cl-world-key { margin-top: 0.1rem; font-size: 0.9rem; }
.cl-world-hint { max-width: 36rem; }
.cl-world-key .cl-chip-stain { width: 1.3rem; height: 1.3rem; }
textarea[aria-label="World as text"] { padding: 0.6rem; background-color: #FDFCF8;
  font-family: "Atkinson Hyperlegible Mono", monospace; font-size: 0.95rem;
  line-height: 1.2rem; letter-spacing: calc(1.2rem - 1ch);
  background-image: linear-gradient(#E4EBF4 1px, transparent 1px),
    linear-gradient(90deg, #E4EBF4 1px, transparent 1px);
  background-size: 1.2rem 1.2rem; background-origin: content-box;
  background-position: calc((1ch - 1.2rem) / 2) 0;
  background-attachment: local;
  white-space: pre; overflow-x: auto; }  /* a row of the world is one line, however long */
/* The run toolbar as the incubator's control panel: an enamel plate with four screws, a status
   line (lamp + sentence) with Options, then the generation counter (a dark window with lamp
   digits, like the eyepiece), the lit Run key and the plain keys. */
.st-key-run_bar { position: relative; padding: 0.45rem 1rem 0.7rem; border: 1px solid #C9CFDA;
  border-radius: 6px; background: linear-gradient(#FFFFFF, #EDF0F5);
  box-shadow: inset 0 1px 0 #FFFFFF, 0 1px 2px rgba(46, 42, 92, 0.14); }
.st-key-run_bar::before { content: ""; position: absolute; inset: 0.3rem; pointer-events: none;
  --screw: radial-gradient(circle, #8A91A3 0 0.07rem, #C3C9D5 0.08rem 0.16rem,
    #A5ACBB 0.17rem 0.2rem, transparent 0.21rem);
  background: var(--screw) left top, var(--screw) right top, var(--screw) left bottom,
    var(--screw) right bottom;
  background-size: 0.45rem 0.45rem; background-repeat: no-repeat; }
.st-key-run_bar_head { flex-wrap: nowrap; padding-bottom: 0.35rem;
  border-bottom: 1px solid #D5DAE3; }
/* the status takes the room and wraps its sentence; Options keeps its size at the end */
.st-key-run_bar_head > [data-testid="stElementContainer"] { flex: 1 1 0; min-width: 0; }
.st-key-run_bar_head > [data-testid="stLayoutWrapper"] { flex: 0 0 auto; width: auto; }
.st-key-run_bar_head [data-testid="stPopover"] button { min-height: 0; height: 1.9rem;
  padding: 0 0.6rem; font-size: 0.9rem; }
.cl-plate-label { color: #2E2A5C; font-size: 0.9rem; white-space: nowrap; }
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] .cl-plate-label) {
  flex: 0 0 auto; width: max-content; }
.cl-status { display: flex; align-items: center; gap: 0.55rem; color: #5C6178;
  font-size: 0.9rem; font-variant-numeric: tabular-nums; }
.cl-lamp { flex: none; width: 0.75rem; height: 0.75rem; border-radius: 50%;
  border: 1px solid #7A8094; background: radial-gradient(circle at 35% 30%, #F3F5F8, #C3C9D5); }
.cl-lamp-grown { border-color: #A87410; box-shadow: 0 0 0.45rem rgba(232, 163, 58, 0.75);
  background: radial-gradient(circle at 35% 30%, #FFFEF8, #F2C76E 60%, #E8A33A); }
.cl-lamp-saved { border-color: #2E7A48; box-shadow: 0 0 0.45rem rgba(79, 157, 105, 0.7);
  background: radial-gradient(circle at 35% 30%, #F2FBF4, #7CC596 60%, #4F9D69); }
.cl-lamp-changed { border: 2px solid #A87410; background: #FBF3E0; }
.st-key-run_bar_keys { flex-wrap: wrap; row-gap: 0.6rem; }
/* narrower than usual: all four keys stay on one row at 1440 px, up to 10,000 generations */
.st-key-run_bar_keys :is(.stButton, .stPopover) button { padding-left: 0.5rem;
  padding-right: 0.5rem; }
.st-key-run_bar [data-testid="stNumberInputContainer"] { background: #17162B;
  border-color: #17162B; box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.7); }
.st-key-run_bar [data-testid="stNumberInputContainer"]:focus-within {
  outline: 2px solid #1F5FA6; outline-offset: 2px; }
.st-key-run_bar [data-testid="stNumberInputField"] { color: #FFF3CF; background: transparent;
  font-family: "Atkinson Hyperlegible Mono", monospace; font-size: 1.1rem; font-weight: 700;
  font-variant-numeric: tabular-nums; letter-spacing: 0.04em;
  text-shadow: 0 0 0.4rem rgba(255, 236, 190, 0.45); }
.st-key-run_bar [data-testid="stNumberInputContainer"] button { color: #EEEBF8;
  background: transparent; }
.st-key-run_bar [data-testid="stNumberInputContainer"] button:hover:enabled {
  color: #FFFFFF; background: rgba(238, 235, 248, 0.14); }
.st-key-run_bar_keys :is(.stButton, .stPopover) button { box-shadow: inset 0 1px 0 #FFFFFF,
  0 2px 0 #C3C9D5; background: linear-gradient(#FFFFFF, #F1F3F7); }
.st-key-run_bar_keys :is(.stButton, .stPopover) button[kind="primary"] {
  background: linear-gradient(#2A6DB8, #1F5FA6); box-shadow: inset 0 1px 0 rgba(255, 255, 255,
  0.25), 0 2px 0 #163F70, 0 0 0.8rem rgba(31, 95, 166, 0.25); }
.st-key-run_bar_keys :is(.stButton, .stPopover) button:active:enabled { translate: 0 2px;
  box-shadow: none; }
/* the key shadows above replace the box-shadow Streamlit draws its focus ring with */
.st-key-run_bar_keys :is(.stButton, .stPopover) button:focus-visible {
  outline: 2px solid #1F5FA6; outline-offset: 2px; }
.st-key-run_bar_keys :is(.stButton, .stPopover) button:disabled { box-shadow: none;
  background: #E9ECF1; }
@media (prefers-reduced-motion: reduce) {
  .st-key-run_bar_keys :is(.stButton, .stPopover) button:active:enabled { translate: none; }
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
  font-feature-settings: "liga"; content: var(--cl-tag-icon, "info");
  content: var(--cl-tag-icon, "info") / ""; }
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
/* the hint "Press Enter to submit form" lies over the typed question on a phone */
[data-testid="stForm"] [data-testid="InputInstructions"] { display: none; }
/* the question in the user's own words, under the title it was read as */
.cl-entry-asked { margin: -0.4rem 0 0.2rem; color: #5C6178; font-family: var(--cl-hand);
  font-size: 1.15rem; overflow-wrap: anywhere; }
/* "Show generation ... in the World tab" wraps in a narrow column instead of being cut */
[class*="st-key-entry_"] button[kind="tertiary"] { height: auto; text-align: left; }
[class*="st-key-entry_"] button[kind="tertiary"] :is(div, span, p) { white-space: normal;
  overflow: visible; }
/* a print of the slide, taped in slightly askew */
.cl-taped { position: relative; display: inline-block; margin: 0.8rem 0 0.4rem;
  padding: 0.75rem 0.4rem 0.4rem; background: #FFFFFF; rotate: -0.8deg;
  box-shadow: 0 1px 3px rgba(46, 42, 92, 0.2); }
[class*="st-key-entry_"]:nth-of-type(even) .cl-taped { rotate: 0.7deg; }
/* the tape holds the mount above the picture, never over its cells */
.cl-taped::before { content: ""; position: absolute; top: -0.6rem; left: 50%; width: 4.5rem;
  height: 1.15rem; translate: -50% 0; rotate: 2deg; background: rgba(246, 239, 207, 0.78);
  box-shadow: 0 0 0 1px rgba(190, 178, 130, 0.25); }
.cl-taped img.cl-grid { display: block; max-height: 13rem; min-height: 0; margin: 0;
  border: none; }
@media (max-width: 900px) {  /* a phone, or the narrow column of a tablet */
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


LARGEST_DEFAULT = 2**53 - 1  # JavaScript's largest exact number; Streamlit refuses larger ones


def showing(key: str, value: object, arg: str = "value", options: Sequence | None = None) -> dict:
    """Arguments that make the widget `key` show `value`; `arg` is its parameter for the default,
    and `options` are its choices when that is an index.

    Session state alone is not enough: Streamlit sends a value set there to the browser once. If
    the user clicks something before the browser has loaded the code of that kind of field, the
    next message replaces it, without the value, and the field starts at its own default (0, the
    minimum, empty). The default is sent every time.
    """
    ss = st.session_state
    if key not in ss or ss[key] != value:
        ss[key] = value
    if options is not None:
        return {"key": key, arg: options.index(value) if value in options else 0}
    if isinstance(value, int) and value > LARGEST_DEFAULT:
        return {"key": key}
    return {"key": key, arg: value}


def empty_bench(thing: str, message_html: str) -> None:
    """An empty state: the empty object on the bench (ui/bench.py) and what to do."""
    st.html(bench_html(thing, message_html))


def inject_css() -> None:
    st.html(CSS)


def step_heading_html(number: int, title: str, ready: bool) -> str:
    """Heading of one step of the left column; the steps are a real sequence, so numbered. The
    number sits in a circle, like the protocol's letters; the circle is filled in ink once the
    step is ready (valid), and a screen reader hears "ready" after the title."""
    first = " cl-first" if number == 1 else ""
    state = " cl-ready" if ready else ""
    note = '<span class="cl-sr">, ready</span>' if ready else ""
    return (
        f'<h2 class="cl-step{first}{state}"><span class="cl-step-n">{number}</span>'
        f"{html.escape(title)}{note}</h2>"
    )


def step_heading(number: int, title: str) -> Callable[[bool], None]:
    """Draw the heading (not ready) and return a function that redraws it in place once the
    step's content has shown whether it is ready."""
    slot = st.empty()

    def mark(ready: bool) -> None:
        slot.html(step_heading_html(number, title, ready))

    mark(False)  # drawn at once, so nothing below it moves
    return mark


def no_spellcheck(key: str) -> DeltaGenerator:
    """A container for a text area that holds symbols or code: the browser's spell-check, which
    would underline them in red, is off in it. Streamlit has no option for it. Set on the
    container, as the text area is built anew when its value changes from outside."""
    box = st.container(key=key)
    st.html(
        f"""<script>
        document.querySelector(".st-key-{key}")?.setAttribute("spellcheck", "false");
        </script>""",
        unsafe_allow_javascript=True,
    )
    return box


def swatch(color: str) -> str:
    return f'<span class="cl-swatch" style="background:{html.escape(color)}"></span>'


def plain(text: str) -> str:
    """Text for a Markdown message: what the user typed is shown, never formatted."""
    return re.sub(r"([\\`*_\[\]~$<>:#|&])", r"\\\1", text)


def _issue_lines(issues) -> str:
    return "\n".join(
        f"- `{i.path}` {plain(i.message)}" if i.path else f"- {plain(i.message)}" for i in issues
    )


def render_issues(
    result: ValidationResult,
    error_title: str = "This definition can't be used yet",
    without: Collection[str] = (),
    warnings: bool = True,
) -> None:
    """`without`: messages that are shown elsewhere; `warnings`: whether to show them too."""
    errors = [i for i in result.errors if i.message not in without]
    worth_checking = [i for i in result.warnings if i.message not in without and warnings]
    if errors:
        st.error(_issue_lines(errors), title=error_title)
    if worth_checking:
        st.warning(_issue_lines(worth_checking), title="Worth checking")
