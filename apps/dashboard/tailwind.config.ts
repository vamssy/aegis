import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0a0c12",
          900: "#0e1118",
          850: "#12161f",
          800: "#171c27",
          700: "#222938",
          600: "#323b4f",
          400: "#64708a",
          300: "#8b96ad",
          200: "#b6bfd1",
          100: "#dde2ec",
        },
        agent: {
          technical: "#6366f1",
          fundamental: "#f59e0b",
          sentiment: "#ec4899",
          house: "#10b981",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
