export function Mascot({ className = "h-16 w-16" }) {
  return (
    <svg viewBox="0 0 120 120" className={className} aria-hidden="true">
      <rect x="16" y="40" width="88" height="64" rx="18" fill="#ffd23f" stroke="#241c15" strokeWidth="5" />
      <path d="M16 58h88" stroke="#241c15" strokeWidth="5" />
      <circle cx="46" cy="78" r="6" fill="#241c15" />
      <circle cx="76" cy="78" r="6" fill="#241c15" />
      <path d="M48 92c8 8 18 8 26 0" fill="none" stroke="#241c15" strokeWidth="5" strokeLinecap="round" />
      <rect x="46" y="16" width="28" height="28" rx="8" fill="#e23d2b" stroke="#241c15" strokeWidth="5" />
      <path d="M54 30h12" stroke="#fff8ee" strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}
