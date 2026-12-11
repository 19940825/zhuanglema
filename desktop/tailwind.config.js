/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#ffe7c2",
        card: "#fff8ee",
        ink: "#241c15",
        tomato: "#e23d2b",
        banana: "#ffd23f",
        mint: "#1fa97a",
      },
      fontFamily: {
        display: ['"ZCOOL KuaiLe"', '"Microsoft YaHei"', "cursive"],
        sans: ['"Noto Sans SC"', '"Microsoft YaHei"', "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        stamp: "4px 4px 0 #241c15",
        stampLg: "7px 7px 0 #241c15",
      },
    },
  },
  plugins: [],
};
