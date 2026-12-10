# KodNest Premium Build System

A design system for a serious B2C product. One mind, one voice, no visual drift.

---

## 1. Design Philosophy

- **Calm** — No urgency theater. Space and clarity over density.
- **Intentional** — Every element has a reason. No decoration for its own sake.
- **Coherent** — Same patterns everywhere. Predictable structure.
- **Confident** — Clear hierarchy, generous typography, no hedging.

**Out of scope:** Flashy, loud, playful, hackathon-style. No gradients, glassmorphism, neon colors, or animation noise.

---

## 2. Color System

**Maximum 4 colors across the entire system.**

| Role       | Hex       | Usage |
|-----------|-----------|--------|
| Background | `#F7F6F3` | Page and card backgrounds (off-white) |
| Primary text | `#111111` | Headings, body, primary UI text |
| Accent    | `#8B0000` | Primary actions, key highlights, links (deep red) |
| Success   | Muted green | Success states, confirmations, completed |
| Warning   | Muted amber | Warnings, in-progress, attention needed |

**Success (muted green):** `#3D6B4F`  
**Warning (muted amber):** `#8B6914`

- Use only these. No extra accent colors.
- Borders and dividers: use a light gray derived from `#111111` at low opacity (e.g. 0.08–0.12).
- Disabled/secondary text: primary text at reduced opacity (e.g. 0.6).

---

## 3. Typography

### Headings
- **Font:** Serif. Use a single serif family (e.g. Source Serif 4, Lora, or Libre Baskerville).
- **Style:** Large, confident, generous letter-spacing.
- **Sizes:** Stick to a scale — e.g. 24px, 32px, 40px. No random sizes.
- **Weight:** Regular or medium. No thin or black.

### Body
- **Font:** Clean sans-serif (e.g. Inter, Source Sans 3, or system-ui).
- **Size:** 16–18px.
- **Line height:** 1.6–1.8.
- **Max width for text blocks:** 720px. Never full-bleed long text.

### Rules
- No decorative or display fonts.
- No one-off font sizes. Use the defined scale only.

---

## 4. Spacing System

**Only these values:** `8px`, `16px`, `24px`, `40px`, `64px`.

- Never use 13px, 27px, or any value outside this scale.
- Whitespace is part of the design. Prefer more space over less.
- Apply consistently: padding, margins, gaps.

---

## 5. Global Layout Structure

Every page follows this order, top to bottom:

1. **Top Bar**
2. **Context Header**
3. **Primary Workspace** + **Secondary Panel** (side by side)
4. **Proof Footer**

---

### 5.1 Top Bar

- **Left:** Project name (text only, no icon unless essential).
- **Center:** Progress indicator — "Step X / Y" (e.g. Step 2 / 5). Plain text or minimal visual.
- **Right:** Status badge — one of: **Not Started** | **In Progress** | **Shipped**. Single, clear label.

Style: Minimal. Same background as page or a 1px border-bottom using the light border color. Height aligned to spacing scale (e.g. 64px).

---

### 5.2 Context Header

- **Headline:** Large serif, one line. States the purpose of the screen.
- **Subtext:** One line only. Clear, no hype. Explain what the user is doing here.
- No marketing copy, no exclamation points.

---

### 5.3 Primary Workspace (70% width)

- Where the main product interaction happens.
- Clean cards, predictable components.
- No crowding. Use the spacing scale.
- Content aligns to a consistent grid.

---

### 5.4 Secondary Panel (30% width)

- **Step explanation:** Short. 2–4 sentences max.
- **Copyable prompt box:** Monospace or plain text, with a clear "Copy" action.
- **Buttons (in order):** Copy | Build in Lovable | It Worked | Error | Add Screenshot.
- Calm styling. Same border radius and hover as rest of system. No extra visual weight.

---

### 5.5 Proof Footer (persistent bottom section)

- **Format:** Checklist. One row or compact block.
- **Items:**  
  □ UI Built | □ Logic Working | □ Test Passed | □ Deployed  
- Each checkbox requires user proof input (e.g. link, note, or confirmation).
- Styling: Subtle border-top, background same or one step darker than page. Padding from spacing scale.

---

## 6. Component Rules

### Buttons
- **Primary:** Solid fill `#8B0000` (deep red). White or off-white text.
- **Secondary:** Outlined. Border color = accent or primary text; transparent fill.
- **Same:** Hover effect and border radius on all buttons. No exceptions.
- **Border radius:** One value for the system (e.g. 6px or 8px). Use spacing scale if possible (8px).

### Inputs
- Clean borders (1px, light gray).
- No heavy shadows.
- Clear focus state (e.g. border color = accent, 1px outline).
- Padding from spacing scale (e.g. 12px 16px).

### Cards
- Subtle border (1px, light).
- No drop shadows.
- Balanced padding (16px, 24px, or 40px from scale).

### Consistency
- One border radius for: buttons, inputs, cards.
- One hover treatment: slight darkening or border change, 150–200ms.

---

## 7. Interaction Rules

- **Transitions:** 150–200ms, ease-in-out only.
- No bounce, no parallax, no decorative motion.
- Use for: hover, focus, panel open/close, tab switch.

---

## 8. Error & Empty States

### Errors
- Explain what went wrong in plain language.
- Explain how to fix it (next step or link).
- Never blame the user. Tone: helpful, neutral.

### Empty states
- Provide a clear next action (e.g. "Add your first item" with a button).
- Never leave the user on a dead screen with no path forward.

---

## 9. Summary

- **Colors:** 4 only. Background, primary text, accent, success/warning.
- **Type:** Serif headings, sans body, 16–18px, max 720px for text.
- **Space:** 8, 16, 24, 40, 64px only.
- **Layout:** Top Bar → Context Header → Workspace (70%) + Panel (30%) → Proof Footer.
- **Components:** Same radius, same hover, no shadows on cards, clear focus.
- **Motion:** 150–200ms ease-in-out only.
- **Voice:** Calm, intentional, coherent, confident. One mind designed it.

---

*KodNest Premium Build System — no visual drift.*
