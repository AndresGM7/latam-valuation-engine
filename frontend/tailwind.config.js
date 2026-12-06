/** @type {import('tailwindcss').Config} */

// Every color is a CSS variable (src/index.css): the screen is dark ink on
// paper inverted, print redefines the same variables for a white sheet.
// "navy" keeps its name so 50 is the deepest surface and 900 the main text.
const scale = (prefix, steps) =>
  Object.fromEntries(steps.map((s) => [s, `rgb(var(--${prefix}-${s}) / <alpha-value>)`]));

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        white: "rgb(var(--surface) / <alpha-value>)",
        navy: scale("n", [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950]),
        accent: scale("a", [50, 500, 600, 700]),
        // Notices use the accent; red is kept for errors and negative amounts.
        amber: scale("a", [50, 200, 300, 500, 700, 800, 900]),
        red: scale("r", [50, 200, 500, 600, 700]),
      },
      fontFamily: {
        sans: ['"Piazzolla Variable"', '"Iowan Old Style"', "Georgia", "serif"],
        mono: ['"Chivo Mono Variable"', "ui-monospace", '"SF Mono"', "Menlo", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1.45" }],
        xs: ["0.8125rem", { lineHeight: "1.5" }],
        sm: ["0.9375rem", { lineHeight: "1.5" }],
        base: ["1.0625rem", { lineHeight: "1.6" }],
        lg: ["1.1875rem", { lineHeight: "1.5" }],
        xl: ["1.375rem", { lineHeight: "1.35" }],
        "2xl": ["1.75rem", { lineHeight: "1.2" }],
        "3xl": ["2.25rem", { lineHeight: "1.1" }],
        "4xl": ["3rem", { lineHeight: "1.02" }],
      },
      boxShadow: {
        card: "none",
        elevated: "0 1px 0 rgb(0 0 0 / .5), 0 34px 70px -34px rgb(0 0 0 / .95)",
      },
      borderRadius: {
        DEFAULT: "3px",
        md: "3px",
        lg: "6px",
        xl: "8px",
      },
    },
  },
  plugins: [],
};
