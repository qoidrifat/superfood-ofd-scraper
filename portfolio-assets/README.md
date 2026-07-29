# SuperFood OFD Scraper -- Portfolio Assets

> Organized asset directory for portfolio presentation.
> Last updated: July 28, 2026

## Structure

```
portfolio-assets/
├── screenshots/      PNG screenshots (6 files, 2375 KB)
├── thumbnails/       WebP 16:9 previews
└── demos/            Animated GIF demonstrations
```

## Screenshots

All captured at 2560x1440 (5120x2880 effective @ 2x Retina). Zero console errors.

| # | File | Description |
|---|------|-------------|
| `01-landing-page.png` | Landing page hero -- nav bar, gradient headline, animated stat counters (3 Platforms / 5 Cities / 48 Restaurants / 99.9% Success), CTA buttons, city badges (613 KB) |
| `02-loading-skeleton.png` | Skeleton loading state -- 5 animate-pulse placeholder rows during API data fetch (137 KB) |
| `03-restaurants-filters.png` | Restaurants data browser -- platform/city/rating filters, search input, data table with 7 columns (619 KB) |
| `04-results-table.png` | Full restaurants data table -- 48 restaurants with platform badges, star ratings, prices, pagination (619 KB) |
| `05-analytics-dashboard.png` | Analytics dashboard -- stat cards (Restaurants/Menus/Promotions/Platforms), 3 Chart.js panels (doughnut + 2 bars), quick actions, info cards (301 KB) |
| `06-mobile-dashboard.png` | Mobile responsive view -- 390x844 viewport, vertically stacked cards, no overflow (84 KB) |

## Thumbnails

| File | Source | Format |
|------|--------|--------|
| `cover-dashboard.webp` | 16:9 top-crop from screenshots | WebP, 18 KB |
| `cover-landing.webp` | 16:9 top-crop from screenshots | WebP, 22 KB |

## Demos

| File | Description | Format |
|------|-------------|--------|
| `portfolio-showcase.gif` | Animated walkthrough | GIF, 289 KB |
| `user-flow-demo.gif` | Animated walkthrough | GIF, 548 KB |

## Notes

- **Deduplicated**: 7 duplicate files removed (4 copies of landing page, 2 identical dashboard shots)
- **Temp files removed**: gif-verification.png (Playwright artifact) deleted
- **Named cleanly**: Descriptive English names with number prefixes for ordering
- **Smoke tested**: 8/8 pages passed, zero console errors
- **Build verified**: npm run build passes (CSS: 44 KB, JS: 352 KB)
