# UI/UX Report — Dashboard Improvements

> **Design improvements, visual consistency, and portfolio presentation upgrades.**
> Last updated: July 28, 2026

---

## Dashboard Design Improvements

### 1. Platform Status Matrix (New Component)

**What was added:** `PlatformStatus.svelte` — a visual matrix showing the acquisition status for each OFD platform across public scraping and merchant portal lanes.

**Design decisions:**

| Element | Rationale |
|---------|-----------|
| Color-coded platform badges (blue/emerald/orange) | Matches the existing platform color system used in DataTable badges |
| Left border accent with platform color | Creates visual anchoring — users associate the color with the platform |
| Two-column lane layout (Public Scraping / Merchant Portal) | Side-by-side comparison makes the Tier 3 advantage immediately obvious |
| Status chips with color coding | Green = ready, Amber = limited, Red = blocked — instant readability |
| Infrastructure warning callout | Only shows for platforms that need residential proxy — reduces noise |
| Tier badge (Tier 3) | Visually reinforces the recommended production lane |
| Summary note at bottom | Provides context for the entire matrix |

**Design system compliance:**
- Uses existing `card`, `badge-blue`, `badge-green` class conventions
- Typography matches dashboard: `text-xs` for details, `text-sm` for labels, `font-semibold` for emphasis
- Color palette aligned with existing platform colors (#0070c4 for GrabFood, #059669 for GoFood, #ea580c for ShopeeFood)

### 2. Dashboard Content Restructuring

**What changed:** The Dashboard now flows from:
1. Header → Stat Cards → Quick Actions → Charts → Info Cards → **Platform Status Matrix**

**Why:** The Platform Status Matrix answers the most common question ("which platforms actually work?") that users have when first exploring the dashboard. Placing it at the bottom ensures the user sees the high-level analytics first, then drills into platform-specific status.

---

## Visual Design Principles Applied

### Consistency

| Principle | Application |
|-----------|-------------|
| Color system | Platform colors match DataTable badges (GrabFood=blue, GoFood=green, ShopeeFood=orange) |
| Spacing | `gap-3` between lanes, `gap-4` between platform cards, `p-3` for inner sections — matches existing card spacing |
| Typography | `text-xs` for details, `text-sm` for labels, `font-semibold` for headings — consistent with rest of dashboard |
| Border radius | `rounded-lg` for inner sections, `rounded-xl` for outer card — matches existing component conventions |

### Clarity

- Status chips use familiar traffic-light colors (green=ready, amber=limited, red=blocked)
- Each platform card has a clear visual hierarchy: Platform Name → Tier Badge → Lane Status → Details
- Infrastructure warnings are visually distinct (amber background with info icon)
- Summary note at the bottom provides architectural context

### Professionalism

- Cards have hover shadow effect (`hover:shadow-md transition-shadow`)
- Left border accent with platform color adds premium feel
- Status chips are compact with rounded borders (similar to badges used elsewhere)
- No design elements are purely decorative — every visual element communicates information

---

## Before vs After

### Old Data Coverage Card

```
Data Coverage
├── GoFood       ✅ Available
├── GrabFood     ✅ Available
└── ShopeeFood   ✅ Available
```

**Problems:**
- Misleading — all platforms shown as equally "Available"
- No distinction between public scraping and merchant portal
- No indication of infrastructure requirements
- No guidance on production readiness

### New Platform Status Matrix

```
Platform Status                          [Production]
┌─────────────────────────────────────────────────────────┐
│ 🔵 GrabFood  ──── Tier 3                                │
│ ┌──────────────┐  ┌──────────────────┐                  │
│ │ ⚠️ Limited   │  │ ✅ Production    │                  │
│ │ Public       │  │ Merchant Portal  │                  │
│ │ Scraping     │  │                  │                  │
│ └──────────────┘  └──────────────────┘                  │
│ ⚠️ Requires residential proxy                           │
├─────────────────────────────────────────────────────────┤
│ 🟢 GoFood  ──── Tier 3                                  │
│ ┌──────────────┐  ┌──────────────────┐                  │
│ │ ❌ Blocked    │  │ ✅ Production    │                  │
│ │ Public       │  │ Merchant Portal  │                  │
│ │ Scraping     │  │                  │                  │
│ └──────────────┘  └──────────────────┘                  │
├─────────────────────────────────────────────────────────┤
│ 🟠 ShopeeFood  ──── Tier 3                              │
│ ┌──────────────┐  ┌──────────────────┐                  │
│ │ ❌ Unavailable│  │ ✅ Production    │                  │
│ │ Public       │  │ Merchant Portal  │                  │
│ │ Scraping     │  │                  │                  │
│ └──────────────┘  └──────────────────┘                  │
└─────────────────────────────────────────────────────────┘
│ ✅ Production recommendation: All 3 platforms via Tier 3 │
└─────────────────────────────────────────────────────────┘
```

---

## Portfolio Presentation Enhancements

| Improvement | Application |
|-------------|-------------|
| First visual impression | Landing page with premium SaaS hero section |
| Analytics demonstration | Stat cards, 3 Chart.js panels, reactive data binding |
| Platform architecture | Platform Status Matrix showing 4-tier strategy |
| Merchant integration | Merchant Onboarding page with TOTP and session management |
| Data quality | Rich data tables with filters, search, pagination, modals |
| Responsive design | 390x844 mobile viewport, no overflow, preserved readability |

---

## Design System References

The dashboard design follows a single design system:
- **Framework:** Tailwind-like utility classes with custom surface/brand color tokens
- **Typography:** System font stack, `text-sm` body, `text-xs` details
- **Cards:** White background, `border border-surface-200`, `rounded-xl`, `shadow-sm`
- **Badges:** `rounded-full`, colored background, `text-xs font-medium`
- **Buttons:** `btn-primary` (brand fill), `btn-secondary` (outline), `btn-ghost` (transparent)
- **Animations:** `animate-fade-in`, `animate-slide-up`, `transition-fade`, `animate-pulse` (skeletons)
