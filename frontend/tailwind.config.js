/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        /* Same token names as before, so every existing page keeps working.
           The 4 themed tokens read CSS variables, set per role in index.css via
           data-theme="admin" | "inspector" | "cashier". */
        nisha: {
          green: "rgb(var(--nisha-brand) / <alpha-value>)",       // main brand colour (buttons, links, active states)
          "green-dark": "rgb(var(--nisha-dark) / <alpha-value>)", // deepest surface (sidebar, hero)
          "green-soft": "rgb(var(--nisha-soft) / <alpha-value>)", // soft tint (selected rows, highlights)
          orange: "rgb(var(--nisha-accent) / <alpha-value>)",     // bright accent (now YELLOW; token name kept so pages keep working)
          yellow: "#FFC93C",
          "yellow-dark": "#B07A00",
          blue: "#0B6FA8",
          red: "#C62828", // errors and destructive actions only
          cream: "#F6FBF7",
          ink: "#062B16",
          sky: "#BFE7FF",
          mint: "#C9F1D6",
        },
      },
      fontFamily: {
        sans: ['"Inter Variable"', "Inter", '"Segoe UI"', "system-ui", '"Noto Sans Tamil"', "Roboto", "Arial", "sans-serif"],
        display: ["Poppins", '"Inter Variable"', '"Segoe UI"', '"Noto Sans Tamil"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,.06), 0 6px 18px -6px rgba(16,24,40,.12)",
        lift: "0 12px 30px -8px rgb(var(--nisha-accent) / .35), 0 4px 10px -4px rgba(16,24,40,.12)",
        glow: "0 8px 24px -6px rgb(var(--nisha-accent) / .6)",
        "glow-red": "0 8px 24px -6px rgba(198,40,40,.55)",
      },
      keyframes: {
        "fade-up": { "0%": { opacity: 0, transform: "translateY(14px)" }, "100%": { opacity: 1, transform: "none" } },
        pop: { "0%": { opacity: 0, transform: "scale(.94)" }, "100%": { opacity: 1, transform: "none" } },
        "slide-down": { "0%": { opacity: 0, transform: "translateY(-8px)" }, "100%": { opacity: 1, transform: "none" } },
        "slide-in-left": { "0%": { opacity: 0, transform: "translateX(-16px)" }, "100%": { opacity: 1, transform: "none" } },
        float: { "0%,100%": { transform: "translateY(0) rotate(0)" }, "50%": { transform: "translateY(-14px) rotate(3deg)" } },
        shimmer: { "0%": { backgroundPosition: "-200% 0" }, "100%": { backgroundPosition: "200% 0" } },
        "row-in": { "0%": { opacity: 0, transform: "translateX(-10px)", backgroundColor: "rgb(var(--nisha-soft))" }, "100%": { opacity: 1, transform: "none" } },
      },
      animation: {
        "fade-up": "fade-up .45s cubic-bezier(.2,.8,.2,1) backwards",
        pop: "pop .25s ease-out backwards",
        "slide-down": "slide-down .25s ease-out backwards",
        "slide-in-left": "slide-in-left .4s cubic-bezier(.2,.8,.2,1) backwards",
        float: "float 7s ease-in-out infinite",
        shimmer: "shimmer 3s linear infinite",
        "row-in": "row-in .5s ease-out backwards",
      },
    },
  },
  plugins: [],
};