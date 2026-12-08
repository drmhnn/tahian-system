// Tailwind build configuration. The palette is also emitted as CSS variables.
const tahianColors = {
  sidebar: '#242424',
  brand: '#D9A441',
  'brand-hover': '#E7B75F',
  accent: '#77531D',
  neutral: '#DDD5C8',
  canvas: '#F3F1ED',
  surface: '#FFFFFF',
  ink: '#181818',
  muted: '#55514B',
  line: '#DDD5C8',
  soft: '#EFEBE4',
  rosebg: '#F9EAEB',
  wine: '#893649',
  moss: '#365C46',
  sage: '#EAF2EA',
  sand: '#FBF0DF',
  ochre: '#79511D',
  'table-header': '#F2F1EF',
  'cash-panel': '#F1F7F2',
  'gcash-panel': '#EFF5FC',
  'gcash-ink': '#244E76',
  'gcash-icon': '#DFECFA'
};

module.exports = {
  // Paths are relative to the project root (run the build from there).
  content: ['./templates/**/*.html', './static/app.js'],
  theme: {
    extend: {
      colors: tahianColors,
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif']
      }
    }
  },
  plugins: [
    function ({ addBase }) {
      const colors = Object.entries(tahianColors).map(([name, color]) => ['--' + name, color]);
      addBase({ ':root': Object.fromEntries(colors) });
    }
  ]
};
