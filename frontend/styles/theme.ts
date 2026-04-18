export const colors = {
  bg: {
    page:    "#0d1117",
    card:    "#161b22",
    surface: "#1c2128",
    input:   "#0d1117",
  },
  border: "#30363d",
  text: {
    primary:   "#e6edf3",
    secondary: "#8b949e",
    muted:     "#6e7681",
  },
  accent: {
    blue:   "#388bfd",
    green:  "#3fb950",
    red:    "#f85149",
    amber:  "#d29922",
    purple: "#a371f7",
  },
} as const;

export const badge = {
  ok:               { bg: "#0f2a1a", color: "#3fb950", border: "#1a4731" },
  partial_with_issues: { bg: "#2a1f0a", color: "#d29922", border: "#4a3510" },
  failed:           { bg: "#2a0a0a", color: "#f85149", border: "#4a1010" },
  initialized:      { bg: "#0a1a2a", color: "#388bfd", border: "#0d3060" },
} as const;

export const font = {
  mono: "'SF Mono', 'Fira Code', 'Cascadia Code', 'Consolas', monospace",
  sans: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
} as const;

export const radius = { sm: "6px", md: "8px", lg: "12px" } as const;
export const space  = { xs: "4px", sm: "8px", md: "16px", lg: "24px", xl: "40px" } as const;
