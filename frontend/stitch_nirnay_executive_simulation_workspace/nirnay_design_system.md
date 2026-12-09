---
name: "Nirnay Terminal"
description: "Dense, distraction-free dark-mode workspace for AI-powered business decision-making simulations."
---

## Overview

Nirnay is an executive decision-making terminal for MBA and management students. Inspired by LeetCode's split-pane workspace, Linear, VS Code, and financial research terminals, the interface prioritizes information density, modular scannability, and analytical rigor over decorative aesthetics. Every surface is restrained, flat, and high-contrast so students can interrogate stakeholders, inspect exhibits and financials, and commit consequential strategic decisions without visual noise.

## Colors

The palette is strictly dark mode, anchored on a near-black application canvas (`#101113`), charcoal workspace panels (`#1C1D20`), and crisp 1px neutral borders (`#303238`). Primary actions use a restrained emerald green (`#047857` fill with `#FFFFFF` text for AA contrast, and `#34D399` for emerald text/indicators on dark surfaces). Each executive stakeholder carries a muted, distinct identity hue for instant visual attribution in group deliberations.

```yaml
colors:
  background: "#101113"
  on-background: "#EAECEF"
  surface: "#1C1D20"
  on-surface: "#EAECEF"
  surface-container-lowest: "#101113"
  surface-container-low: "#151619"
  surface-container: "#222428"
  surface-container-high: "#282A2F"
  on-surface-variant: "#9CA3AF"
  outline: "#6B7280"
  outline-variant: "#303238"
  primary: "#047857"
  on-primary: "#FFFFFF"
  primary-bright: "#34D399"
  primary-container: "#0E3327"
  on-primary-container: "#6EE7B7"
  secondary: "#94A3B8"
  on-secondary: "#0F172A"
  error: "#F87171"
  on-error: "#450A0A"
  error-container: "#3B181A"
  on-error-container: "#FCA5A5"
  warning: "#FBBF24"
  on-warning: "#422006"
  warning-container: "#332510"
  on-warning-container: "#FDE68A"
  stakeholder-cfo: "#60A5FA"
  stakeholder-cmo: "#E2A04E"
  stakeholder-coo: "#A78BFA"
  stakeholder-board: "#E87996"
  stakeholder-ceo: "#34D399"
```

## Typography

**Inter** handles all UI chrome, executive dialogue, and case briefs with tight tracking and compact line heights. **Red Hat Mono** handles financial tables, session timers, exhibit codes, and KPI figures with `tabular-nums` alignment. Use inline SVG Lucide-style outline icons (`16px`–`18px`, `stroke-width="1.75"`) rather than icon fonts or emojis.

```yaml
typography:
  title-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: -0.2px
  title-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: -0.1px
  title-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 19px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 17px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Red Hat Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Red Hat Mono"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0px
```

## Layout & Spacing

The workspace uses a full-viewport (`1440×900`) CSS Grid split-pane layout with a `44px` top navigation bar and thin `4px` draggable-style panel separators (`#101113` gutter with `#303238` 1px borders). No permanent sidebar is used. Each panel has its own `36px`–`38px` tab header bar and independently scrollable body. Compact `4px` base spacing unit keeps controls, tables, and executive messages tight and scannable.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 20px
  2xl: 24px
```

## Elevation & Depth

Flat, border-driven hierarchy with zero drop shadows, zero gradients, and zero glassmorphism/backdrop-blur. Depth is communicated strictly through tonal stepping (`#101113` canvas → `#151619` recessed headers/inputs → `#1C1D20` panel surfaces → `#222428` hover/sub-cards) and `1px solid #303238` structural dividers.

## Shapes

Crisp, technical geometry with small corner radii (`4px`–`8px`). Panels use `6px`–`8px` corners; buttons, inputs, tabs, and citation chips use `4px`–`6px` corners. No pill-shaped or oversized rounded containers.

```yaml
rounded:
  none: 0px
  sm: 4px
  DEFAULT: 6px
  md: 6px
  lg: 8px
  full: 9999px
```

## Motion & Micro-interaction

Snappy, mechanical transitions (`100ms`–`120ms ease-out`) on tab switches, hover states, and panel focus. No decorative loops, pulsing dots, or layout-animating transitions.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  panel-toggle:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
```

## Voice & Content Strategy

Concise, executive, and analytical. Use sentence case for tabs, buttons, and labels. Financial and operational figures use `tabular-nums` with explicit units (`€`, `%`, `units`, `bps`). Action buttons use clear verb-noun phrasing (`Commit Decision`, `Attach Evidence`, `View Exhibit`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
