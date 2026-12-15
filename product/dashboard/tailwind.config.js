/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Read from tokens.css so Clipn's visual theme can change without
        // hard-coded Tailwind colours overriding the design tokens.
        paper: "rgb(var(--rgb-paper) / <alpha-value>)",
        paper2: "rgb(var(--rgb-paper2) / <alpha-value>)",
        paper3: "rgb(var(--rgb-paper3) / <alpha-value>)",
        ink: "rgb(var(--rgb-ink) / <alpha-value>)",
        ink2: "rgb(var(--rgb-ink2) / <alpha-value>)",
        muted: "rgb(var(--rgb-muted) / <alpha-value>)",
        brass: "rgb(var(--rgb-brass) / <alpha-value>)",
        brassink: "rgb(var(--rgb-brassink) / <alpha-value>)",
        coral: "rgb(var(--rgb-coral) / <alpha-value>)",
        ok: "rgb(var(--rgb-ok) / <alpha-value>)",
        warn: "rgb(var(--rgb-warn) / <alpha-value>)",
        danger: "rgb(var(--rgb-danger) / <alpha-value>)",
        // legacy aliases so untouched files degrade gracefully
        background: "rgb(var(--rgb-paper) / <alpha-value>)",
        surface: "rgb(var(--rgb-paper2) / <alpha-value>)",
        primary: "rgb(var(--rgb-brass) / <alpha-value>)",
        accent: "rgb(var(--rgb-coral) / <alpha-value>)",
      },
      fontFamily: {
        display: "var(--font-display)",
        body: "var(--font-body)",
        sans: "var(--font-body)",
        serif: "var(--font-display)",
        mono: "var(--font-mono)",
      },
      borderColor: {
        rule: "var(--color-rule)",
        rule2: "var(--color-rule-2)",
      },
      borderRadius: {
        card: "var(--radius-card)",
        input: "var(--radius-input)",
      },
      fontSize: {
        micro: ["10.5px", { letterSpacing: "0.10em" }],
      },
      transitionTimingFunction: {
        out: "var(--ease-out)",
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'fade': 'fadeIn 0.4s var(--ease-out)',
        // mobile shell: the nav drawer flies in from the edge, sheets rise
        'slide-in-left': 'slideInLeft 0.24s var(--ease-out)',
        'sheet-up': 'sheetUp 0.26s var(--ease-out)',
      },
      keyframes: {
        fadeIn: {
          from: { opacity: '0' },
          to: { opacity: '1' },
        },
        slideInLeft: {
          from: { transform: 'translateX(-100%)' },
          to: { transform: 'translateX(0)' },
        },
        sheetUp: {
          from: { transform: 'translateY(12px)', opacity: '0' },
          to: { transform: 'translateY(0)', opacity: '1' },
        },
      },
    },
  },
  plugins: [],
}
